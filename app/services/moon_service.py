"""Lunar ephemeris, phases, elongation, and moonset calculations via PyMeeus."""

from __future__ import annotations

import calendar
import math
from datetime import date, datetime, time, timedelta
from typing import Literal, Optional

from pymeeus.Angle import Angle
from pymeeus.Earth import Earth
from pymeeus.Epoch import Epoch
from pymeeus.Moon import Moon

from app.core.astro_utils import (
    angular_separation_deg,
    bennett_refraction_deg,
    datetime_to_epoch_ut,
    dip_of_horizon_deg,
    equatorial_to_horizontal_north,
    find_root_brent,
    get_zoneinfo,
    local_hour_angle_deg,
    make_angle_value,
    make_ra_value,
    make_time_value_from_jd_ut,
    moon_equatorial_geocentric,
    normalize_deg_360,
    sun_equatorial_geocentric,
    tt_epoch_to_ut_epoch,
    ut_epoch_to_tt_epoch,
)
from app.core.config import STANDARD_REFRACTION_ARCMIN
from app.schemas import (
    LocationInfo,
    MoonPhaseItem,
    MoonPhasesResponse,
    MoonPositionData,
    MoonPositionResponse,
)

PHASE_MAP: list[tuple[str, Literal["new_moon", "first_quarter", "full_moon", "last_quarter"], str]] = [
    ("new", "new_moon", "New Moon (Ijtima' / Muhak)"),
    ("first", "first_quarter", "First Quarter (Tarbi' Awal)"),
    ("full", "full_moon", "Full Moon (Badr / Purnama)"),
    ("last", "last_quarter", "Last Quarter (Tarbi' Akhir)"),
]


def _classify_moon_phase(elongation_deg: float, waxing: bool) -> str:
    if elongation_deg < 7.0:
        return "New Moon (Ijtima')"
    if waxing:
        if elongation_deg < 83.0:
            return "Waxing Crescent (Hilal / Bulan Sabit Muda)"
        if elongation_deg <= 97.0:
            return "First Quarter (Tarbi' Awal)"
        if elongation_deg < 173.0:
            return "Waxing Gibbous (Ahdab Awal)"
        return "Full Moon (Badr / Purnama)"
    else:
        if elongation_deg > 173.0:
            return "Full Moon (Badr / Purnama)"
        if elongation_deg > 97.0:
            return "Waning Gibbous (Ahdab Akhir)"
        if elongation_deg >= 83.0:
            return "Last Quarter (Tarbi' Akhir)"
        return "Waning Crescent (Bulan Sabit Tua)"


def moon_full_state_at_jd_ut(
    jd_ut: float, lat_deg: float, lon_east_deg: float, elev_m: float = 0.0
) -> dict[str, float | str]:
    """Compute geocentric, topocentric, horizontal, and elongation data for the Moon."""
    ep_ut = Epoch(jd_ut)
    ep_tt, dt_sec = ut_epoch_to_tt_epoch(ep_ut)

    sun = sun_equatorial_geocentric(ep_tt)
    moon = moon_equatorial_geocentric(ep_tt)

    # Geocentric local hour angle and horizontal coords
    moon_lha_geo = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, moon["ra"])
    az_geo, alt_haqiqi = equatorial_to_horizontal_north(moon_lha_geo, moon["dec"], lat_deg)

    # Topocentric parallax correction using PyMeeus Earth.parallax_correction
    # Note: Moon equatorial distance converted to AU inside moon_equatorial_geocentric
    moon_ra_topo, moon_dec_topo = Earth.parallax_correction(
        Angle(moon["ra"]),
        Angle(moon["dec"]),
        Angle(lat_deg),
        moon["dist_au"],
        Angle(moon_lha_geo),
        height=elev_m,
    )
    moon_ra_topo_deg = normalize_deg_360(float(moon_ra_topo()))
    moon_dec_topo_deg = float(moon_dec_topo())
    moon_lha_topo = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, moon_ra_topo_deg)
    az_topo, alt_topo_center = equatorial_to_horizontal_north(moon_lha_topo, moon_dec_topo_deg, lat_deg)

    # Sun topocentric horizontal (parallax tiny ~8.8", still applied cleanly)
    sun_lha_geo = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, sun["ra"])
    sun_ra_topo, sun_dec_topo = Earth.parallax_correction(
        Angle(sun["ra"]),
        Angle(sun["dec"]),
        Angle(lat_deg),
        sun["r_au"],
        Angle(sun_lha_geo),
        height=elev_m,
    )
    sun_ra_topo_deg = normalize_deg_360(float(sun_ra_topo()))
    sun_dec_topo_deg = float(sun_dec_topo())
    sun_lha_topo = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, sun_ra_topo_deg)
    sun_az, sun_alt_topo = equatorial_to_horizontal_north(sun_lha_topo, sun_dec_topo_deg, lat_deg)

    # Dip & refraction (using topocentric center altitude)
    dip_deg = dip_of_horizon_deg(elev_m)
    ref_deg = bennett_refraction_deg(alt_topo_center)
    # Apparent center altitude (with parallax, refraction, dip)
    alt_mari_center = alt_topo_center + ref_deg + dip_deg
    # Apparent upper-limb altitude (adding semi-diameter for hilal visibility horizon check)
    alt_mari_upper = alt_mari_center + moon["sd"]

    # Geocentric & topocentric elongation (angular separation Moon-Sun)
    elong_geo = angular_separation_deg(moon["ra"], moon["dec"], sun["ra"], sun["dec"])
    elong_topo = angular_separation_deg(
        moon_ra_topo_deg, moon_dec_topo_deg, sun_ra_topo_deg, sun_dec_topo_deg
    )

    # Illuminated fraction (%) via PyMeeus
    illum_frac = float(Moon.illuminated_fraction_disk(ep_tt)) * 100.0

    # Waxing vs waning from ecliptic longitude difference (Moon - Sun)
    ecl_diff = normalize_deg_360(moon["lon"] - sun["lon"])
    waxing = ecl_diff < 180.0

    # Approximate moon age since last new moon (TT -> UT)
    prev_new_tt = Moon.moon_phase(ep_tt, target="new")
    if prev_new_tt.jde() > ep_tt.jde():
        prev_new_tt = Moon.moon_phase(Epoch(ep_tt.jde() - 29.530588861), target="new")
    moon_age_days = max(0.0, ep_tt.jde() - prev_new_tt.jde())

    return {
        "delta_t": dt_sec,
        "moon_ra": moon["ra"],
        "moon_dec": moon["dec"],
        "moon_lon": moon["lon"],
        "moon_lat": moon["lat"],
        "moon_dist_km": moon["dist_km"],
        "moon_hp": moon["hp"],
        "moon_sd": moon["sd"],
        "moon_ra_topo": moon_ra_topo_deg,
        "moon_dec_topo": moon_dec_topo_deg,
        "moon_az": az_topo,
        "moon_az_geo": az_geo,
        "moon_alt_haqiqi": alt_haqiqi,
        "moon_alt_topo_center": alt_topo_center,
        "moon_alt_mari_center": alt_mari_center,
        "moon_alt_mari_upper": alt_mari_upper,
        "sun_ra": sun["ra"],
        "sun_dec": sun["dec"],
        "sun_lon": sun["lon"],
        "sun_lat": sun["lat"],
        "sun_az": sun_az,
        "sun_alt_topo": sun_alt_topo,
        "refraction_deg": ref_deg,
        "dip_deg": dip_deg,
        "elong_geo": elong_geo,
        "elong_topo": elong_topo,
        "illum_pct": illum_frac,
        "moon_age_days": moon_age_days,
        "phase_name": _classify_moon_phase(elong_geo, waxing),
        "bright_limb_deg": float(Moon.position_bright_limb(ep_tt)()),
    }


def find_moonset_after_jd_ut(
    start_jd_ut: float,
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    max_hours: float = 24.0,
) -> Optional[float]:
    """Find the next moonset (upper limb touching apparent depressed horizon) after ``start_jd_ut``.

    Also checks slightly before ``start_jd_ut`` (up to 6 hours) if the Moon is already below horizon
    at sunset (to report moonset before ghurub for mukuts negative cases).
    """
    dip_deg = dip_of_horizon_deg(elev_m)
    ref_deg = STANDARD_REFRACTION_ARCMIN / 60.0

    def f_upper_alt(jd: float) -> float:
        ep_ut = Epoch(jd)
        ep_tt, _ = ut_epoch_to_tt_epoch(ep_ut)
        moon = moon_equatorial_geocentric(ep_tt)
        lha_geo = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, moon["ra"])
        m_ra_t, m_dec_t = Earth.parallax_correction(
            Angle(moon["ra"]),
            Angle(moon["dec"]),
            Angle(lat_deg),
            moon["dist_au"],
            Angle(lha_geo),
            height=elev_m,
        )
        lha_t = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, float(m_ra_t()))
        _, alt_topo = equatorial_to_horizontal_north(lha_t, float(m_dec_t()), lat_deg)
        # Upper limb apparent horizon: alt_topo + sd + ref + dip = 0
        return alt_topo + moon["sd"] + ref_deg + dip_deg

    # First check if Moon is above apparent horizon at start_jd_ut
    if f_upper_alt(start_jd_ut) >= 0.0:
        search_start = start_jd_ut
        search_end = start_jd_ut + max_hours / 24.0
    else:
        # Moon already set; search backwards up to 12 hours for the moonset preceding sunset
        search_start = start_jd_ut - 12.0 / 24.0
        search_end = start_jd_ut

    steps = 48
    dt = (search_end - search_start) / steps
    prev_jd = search_start
    prev_val = f_upper_alt(prev_jd)
    for i in range(1, steps + 1):
        curr_jd = search_start + i * dt
        curr_val = f_upper_alt(curr_jd)
        if prev_val >= 0.0 > curr_val:
            return find_root_brent(f_upper_alt, prev_jd, curr_jd, tol=1e-8)
        prev_jd = curr_jd
        prev_val = curr_val
    return None


def get_moon_position(
    dt_local: datetime,
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    tz_name: str,
) -> MoonPositionResponse:
    """Build complete lunar ephemeris response for a local datetime and location."""
    ep_ut = datetime_to_epoch_ut(dt_local)
    jd_ut = ep_ut.jde()
    data = moon_full_state_at_jd_ut(jd_ut, lat_deg, lon_east_deg, elev_m)

    return MoonPositionResponse(
        timestamp=make_time_value_from_jd_ut(jd_ut, tz_name),
        location=LocationInfo(
            latitude=lat_deg,
            longitude=lon_east_deg,
            elevation_m=elev_m,
            timezone=tz_name,
        ),
        delta_t_seconds=round(float(data["delta_t"]), 3),
        moon=MoonPositionData(
            right_ascension=make_ra_value(float(data["moon_ra"])),
            declination=make_angle_value(float(data["moon_dec"])),
            ecliptic_longitude=make_angle_value(float(data["moon_lon"])),
            ecliptic_latitude=make_angle_value(float(data["moon_lat"])),
            distance_km=round(float(data["moon_dist_km"]), 2),
            horizontal_parallax=make_angle_value(float(data["moon_hp"])),
            semi_diameter=make_angle_value(float(data["moon_sd"])),
            illuminated_fraction_percent=round(float(data["illum_pct"]), 3),
            azimuth=make_angle_value(float(data["moon_az"])),
            altitude_haqiqi=make_angle_value(float(data["moon_alt_haqiqi"])),
            altitude_topocentric=make_angle_value(float(data["moon_alt_topo_center"])),
            altitude_mari=make_angle_value(float(data["moon_alt_mari_center"])),
            refraction_arcmin=round(float(data["refraction_deg"]) * 60.0, 3),
            dip_arcmin=round(float(data["dip_deg"]) * 60.0, 3),
            elongation_geocentric=make_angle_value(float(data["elong_geo"])),
            elongation_topocentric=make_angle_value(float(data["elong_topo"])),
            moon_age_days=round(float(data["moon_age_days"]), 4),
            phase_name=str(data["phase_name"]),
        ),
    )


def get_moon_phases_for_month(year: int, month: int, tz_name: str) -> MoonPhasesResponse:
    """Return all lunar phases occurring in ``year-month`` (in local timezone)."""
    tz = get_zoneinfo(tz_name)
    last_day = calendar.monthrange(year, month)[1]
    start_local = datetime.combine(date(year, month, 1), time(0, 0, 0), tzinfo=tz)
    end_local = datetime.combine(date(year, month, last_day), time(23, 59, 59), tzinfo=tz)
    start_jd_ut = datetime_to_epoch_ut(start_local).jde()
    end_jd_ut = datetime_to_epoch_ut(end_local).jde()

    # Sample across the month with margin to guarantee no phase is missed
    sample_offsets = [-10, 0, 10, 20, 30, 40]
    found: dict[tuple[str, int], MoonPhaseItem] = {}

    for target, phase_id, phase_label in PHASE_MAP:
        for offset in sample_offsets:
            sample_dt = start_local + timedelta(days=offset)
            sample_ep_ut = datetime_to_epoch_ut(sample_dt)
            sample_ep_tt, _ = ut_epoch_to_tt_epoch(sample_ep_ut)
            phase_ep_tt = Moon.moon_phase(sample_ep_tt, target=target)
            phase_ep_ut, dt_sec = tt_epoch_to_ut_epoch(phase_ep_tt)
            jd_ut = phase_ep_ut.jde()
            if start_jd_ut <= jd_ut <= end_jd_ut:
                key = (phase_id, int(round(jd_ut)))
                if key not in found:
                    found[key] = MoonPhaseItem(
                        phase=phase_label,
                        phase_id=phase_id,
                        time=make_time_value_from_jd_ut(jd_ut, tz_name),
                        julian_day_tt=round(phase_ep_tt.jde(), 8),
                        delta_t_seconds=round(dt_sec, 3),
                    )

    phases = sorted(found.values(), key=lambda p: p.time.julian_day)
    return MoonPhasesResponse(
        year=year,
        month=month,
        timezone=tz_name,
        phases=phases,
    )
