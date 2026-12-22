"""Hisab awal bulan Hijriah, ijtima', and hilal visibility criteria (MABIMS & Wujudul Hilal)."""

from __future__ import annotations

import calendar
import math
from datetime import date, datetime, time, timedelta

from pymeeus.Epoch import Epoch
from pymeeus.Moon import Moon

from app.core.astro_utils import (
    datetime_to_epoch_ut,
    get_zoneinfo,
    make_angle_value,
    make_time_value_from_jd_ut,
    moon_equatorial_geocentric,
    normalize_deg_180,
    sun_equatorial_geocentric,
    tt_epoch_to_ut_epoch,
    ut_epoch_to_tt_epoch,
)
from app.core.config import (
    HIJRI_MONTHS,
    MABIMS_MIN_ALTITUDE_DEG,
    MABIMS_MIN_ELONGATION_DEG,
)
from app.schemas import (
    HilalCriteriaResponse,
    HilalEvaluation,
    IjtimaResponse,
    LocationInfo,
)
from app.services.moon_service import find_moonset_after_jd_ut, moon_full_state_at_jd_ut
from app.services.sun_service import sun_rise_transit_set_for_date


def _format_mukuts(minutes: float) -> str:
    sign = "-" if minutes < 0 else ""
    total_sec = int(round(abs(minutes) * 60.0))
    mins, secs = divmod(total_sec, 60)
    return f"{sign}{mins}m {secs:02d}s"


def _estimate_next_hijri_month(greg_date: date) -> str:
    y, m, d = Epoch.gregorian2moslem(greg_date.year, greg_date.month, greg_date.day)
    # Candidate month starting after this ijtima'
    next_m = (int(m) % 12) + 1
    next_y = int(y) + (1 if next_m == 1 else 0)
    return f"{HIJRI_MONTHS[next_m - 1]} {next_y} H"


def get_ijtima_for_month(year: int, month: int, tz_name: str) -> IjtimaResponse:
    """Find the exact geocentric conjunction (ijtima' / New Moon) in ``year-month``."""
    tz = get_zoneinfo(tz_name)
    last_day = calendar.monthrange(year, month)[1]
    start_local = datetime.combine(date(year, month, 1), time(0, 0, 0), tzinfo=tz)
    end_local = datetime.combine(date(year, month, last_day), time(23, 59, 59), tzinfo=tz)
    start_jd_ut = datetime_to_epoch_ut(start_local).jde()
    end_jd_ut = datetime_to_epoch_ut(end_local).jde()

    chosen_tt = None
    chosen_ut = None
    chosen_dt_sec = 0.0

    for offset in (-5, 5, 15, 25, 35):
        probe_ut = datetime_to_epoch_ut(start_local + timedelta(days=offset))
        probe_tt, _ = ut_epoch_to_tt_epoch(probe_ut)
        nm_tt = Moon.moon_phase(probe_tt, target="new")
        nm_ut, dt_sec = tt_epoch_to_ut_epoch(nm_tt)
        if start_jd_ut <= nm_ut.jde() <= end_jd_ut:
            chosen_tt = nm_tt
            chosen_ut = nm_ut
            chosen_dt_sec = dt_sec
            break

    # Rare case: month without New Moon (e.g., short February); pick nearest New Moon
    if chosen_tt is None or chosen_ut is None:
        mid_ut = datetime_to_epoch_ut(start_local + timedelta(days=last_day // 2))
        mid_tt, _ = ut_epoch_to_tt_epoch(mid_ut)
        chosen_tt = Moon.moon_phase(mid_tt, target="new")
        chosen_ut, chosen_dt_sec = tt_epoch_to_ut_epoch(chosen_tt)

    sun = sun_equatorial_geocentric(chosen_tt)
    moon = moon_equatorial_geocentric(chosen_tt)
    ijtima_time = make_time_value_from_jd_ut(chosen_ut.jde(), tz_name)
    cand_date = date.fromisoformat(ijtima_time.date_local)

    return IjtimaResponse(
        year=year,
        month=month,
        timezone=tz_name,
        ijtima=ijtima_time,
        julian_day_tt=round(chosen_tt.jde(), 8),
        delta_t_seconds=round(chosen_dt_sec, 3),
        sun_ecliptic_longitude=make_angle_value(sun["lon"]),
        moon_ecliptic_longitude=make_angle_value(moon["lon"]),
        hijri_month_candidate=_estimate_next_hijri_month(cand_date),
    )


def get_hilal_criteria(
    target_date: date,
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    tz_name: str,
) -> HilalCriteriaResponse:
    """Calculate complete hilal visibility conditions at sunset (ghurub) for ``target_date``."""
    rts = sun_rise_transit_set_for_date(target_date, lat_deg, lon_east_deg, elev_m, tz_name)
    sunset_jd = rts["sunset_jd"]
    if sunset_jd is None:
        raise ValueError(
            f"Matahari tidak terbenam (polar day/night) pada {target_date.isoformat()} di lokasi ini."
        )

    ep_sunset_ut = Epoch(sunset_jd)
    ep_sunset_tt, _ = ut_epoch_to_tt_epoch(ep_sunset_ut)

    # Nearest ijtima' (choose the one closest to sunset_jd)
    nm_tt = Moon.moon_phase(ep_sunset_tt, target="new")
    nm_ut, _ = tt_epoch_to_ut_epoch(nm_tt)
    moon_age_hours = (sunset_jd - nm_ut.jde()) * 24.0

    # Full Moon + Sun state at exact ghurub
    state = moon_full_state_at_jd_ut(sunset_jd, lat_deg, lon_east_deg, elev_m)

    # Moonset relative to sunset
    moonset_jd = find_moonset_after_jd_ut(sunset_jd, lat_deg, lon_east_deg, elev_m, max_hours=18.0)
    mukuts_minutes = None
    mukuts_formatted = None
    if moonset_jd is not None:
        mukuts_minutes = (moonset_jd - sunset_jd) * 1440.0
        mukuts_formatted = _format_mukuts(mukuts_minutes)

    # Azimuth difference (Moon - Sun) wrapped to (-180, 180]
    sun_az = float(state["sun_az"])
    moon_az = float(state["moon_az"])
    az_diff = normalize_deg_180(moon_az - sun_az)

    # Exact Sun geocentric altitude at sunset
    from app.services.sun_service import sun_horizontal_at_jd_ut

    sun_h = sun_horizontal_at_jd_ut(sunset_jd, lat_deg, lon_east_deg, elev_m)
    sun_alt_haqiqi = sun_h["alt_haqiqi"]
    moon_alt_haqiqi = float(state["moon_alt_haqiqi"])
    moon_alt_topo_center = float(state["moon_alt_topo_center"])
    # Apparent upper-limb altitude with parallax + refraction + dip + semi-diameter
    moon_alt_mari = float(state["moon_alt_mari_upper"])

    delta_alt = moon_alt_topo_center - float(state["sun_alt_topo"])
    avg_alt_rad = math.radians(0.5 * (moon_alt_topo_center + float(state["sun_alt_topo"])))
    # Crescent orientation angle (sudut crescens) relative to horizon
    crescent_angle = math.degrees(
        math.atan2(delta_alt, az_diff * math.cos(avg_alt_rad))
    )

    elong_geo = float(state["elong_geo"])
    elong_topo = float(state["elong_topo"])

    # 1) Wujudul Hilal criteria (classic Hisab Hakiki Wujudul Hilal):
    #    - Ijtima' sudah terjadi sebelum ghurub
    #    - Saat ghurub, piringan atas bulan masih di atas ufuk (alt_haqiqi > 0 or upper limb > 0)
    ijtima_before_sunset = moon_age_hours > 0.0
    wujud = ijtima_before_sunset and moon_alt_haqiqi > 0.0
    if wujud:
        wujud_reason = (
            f"Ijtima' telah terjadi {moon_age_hours:.2f} jam sebelum ghurub "
            f"dan tinggi hilal haqiqi positif ({moon_alt_haqiqi:.3f}° > 0°)."
        )
    elif not ijtima_before_sunset:
        wujud_reason = (
            f"Ijtima' belum terjadi saat ghurub (terjadi {abs(moon_age_hours):.2f} jam setelah ghurub)."
        )
    else:
        wujud_reason = (
            f"Ijtima' telah terjadi ({moon_age_hours:.2f} jam sebelum ghurub), "
            f"tetapi tinggi hilal haqiqi masih negatif ({moon_alt_haqiqi:.3f}° ≤ 0°)."
        )

    # 2) Neo-MABIMS Imkanur Rukyat criteria:
    #    - Ijtima' sebelum ghurub
    #    - Tinggi hilal mar'i >= 3.0°
    #    - Elongasi geosentris >= 6.4°
    alt_ok = moon_alt_mari >= MABIMS_MIN_ALTITUDE_DEG
    elong_ok = elong_geo >= MABIMS_MIN_ELONGATION_DEG
    mabims_ok = ijtima_before_sunset and alt_ok and elong_ok
    if mabims_ok:
        mabims_reason = (
            f"Memenuhi kriteria Neo-MABIMS: tinggi mar'i {moon_alt_mari:.3f}° ≥ {MABIMS_MIN_ALTITUDE_DEG}° "
            f"dan elongasi {elong_geo:.3f}° ≥ {MABIMS_MIN_ELONGATION_DEG}°."
        )
        conclusion = "Imkanur Rukyat (MABIMS terpenuhi) — malam ini berpotensi masuk tanggal 1 bulan Hijriah baru."
    else:
        reasons = []
        if not ijtima_before_sunset:
            reasons.append("ijtima' belum terjadi sebelum ghurub")
        if not alt_ok:
            reasons.append(f"tinggi mar'i {moon_alt_mari:.3f}° < {MABIMS_MIN_ALTITUDE_DEG}°")
        if not elong_ok:
            reasons.append(f"elongasi {elong_geo:.3f}° < {MABIMS_MIN_ELONGATION_DEG}°")
        mabims_reason = "Belum memenuhi kriteria Neo-MABIMS: " + ", ".join(reasons) + "."
        if wujud:
            conclusion = (
                "Wujudul Hilal terpenuhi, namun belum memenuhi Imkanur Rukyat Neo-MABIMS "
                "(istikmal / penggenapan bulan menjadi 30 hari menurut MABIMS)."
            )
        else:
            conclusion = "Hilal belum wujud saat ghurub — bulan berjalan digenapkan (istikmal 30 hari)."

    return HilalCriteriaResponse(
        date=target_date.isoformat(),
        location=LocationInfo(
            latitude=lat_deg,
            longitude=lon_east_deg,
            elevation_m=elev_m,
            timezone=tz_name,
        ),
        ghurub_sunset=make_time_value_from_jd_ut(sunset_jd, tz_name),
        moonset=make_time_value_from_jd_ut(moonset_jd, tz_name) if moonset_jd is not None else None,
        ijtima_nearest=make_time_value_from_jd_ut(nm_ut.jde(), tz_name),
        moon_age_at_sunset_hours=round(moon_age_hours, 4),
        mukuts_minutes=round(mukuts_minutes, 3) if mukuts_minutes is not None else None,
        mukuts_formatted=mukuts_formatted,
        sun_azimuth=make_angle_value(sun_az),
        sun_altitude_haqiqi=make_angle_value(sun_alt_haqiqi),
        moon_azimuth=make_angle_value(moon_az),
        azimuth_difference=make_angle_value(az_diff),
        crescent_angle_deg=round(crescent_angle, 3),
        moon_altitude_haqiqi=make_angle_value(moon_alt_haqiqi),
        moon_altitude_topocentric_center=make_angle_value(moon_alt_topo_center),
        moon_altitude_mari=make_angle_value(moon_alt_mari),
        elongation_geocentric=make_angle_value(elong_geo),
        elongation_topocentric=make_angle_value(elong_topo),
        moon_horizontal_parallax=make_angle_value(float(state["moon_hp"])),
        moon_semi_diameter=make_angle_value(float(state["moon_sd"])),
        refraction_arcmin=round(float(state["refraction_deg"]) * 60.0, 3),
        dip_arcmin=round(float(state["dip_deg"]) * 60.0, 3),
        illuminated_fraction_percent=round(float(state["illum_pct"]), 3),
        evaluation=HilalEvaluation(
            wujudul_hilal=wujud,
            wujudul_hilal_reason=wujud_reason,
            mabims_eligible=mabims_ok,
            mabims_min_altitude_deg=MABIMS_MIN_ALTITUDE_DEG,
            mabims_min_elongation_deg=MABIMS_MIN_ELONGATION_DEG,
            mabims_reason=mabims_reason,
            conclusion=conclusion,
        ),
    )
