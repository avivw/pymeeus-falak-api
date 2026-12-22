"""Islamic prayer times (Jadwal Waktu Salat) calculator using PyMeeus."""

from __future__ import annotations

import math
from datetime import date
from typing import Literal, Optional

from pymeeus.Epoch import Epoch

from app.core.astro_utils import (
    dip_of_horizon_deg,
    equatorial_to_horizontal_north,
    equation_of_time_minutes,
    find_root_brent,
    local_day_bounds_jd_ut,
    local_hour_angle_deg,
    make_angle_value,
    make_time_value_from_jd_ut,
    sun_equatorial_geocentric,
    ut_epoch_to_tt_epoch,
)
from app.core.config import (
    DEFAULT_DHUHA_ANGLE,
    DEFAULT_IMSAK_OFFSET_MINUTES,
)
from app.schemas import (
    LocationInfo,
    PrayerTimeEntry,
    PrayerTimesParameters,
    PrayerTimesResponse,
)
from app.services.sun_service import (
    find_sun_altitude_crossing_jd_ut,
    sun_rise_transit_set_for_date,
)


def _find_asr_jd_ut(
    transit_jd: float,
    jd_end: float,
    lat_deg: float,
    lon_east_deg: float,
    shadow_factor: int,
) -> Optional[float]:
    """Find Asr time using dynamic declination: cot(h) = shadow_factor + tan(|lat - dec|)."""

    def f_asr(jd: float) -> float:
        ep_ut = Epoch(jd)
        ep_tt, _ = ut_epoch_to_tt_epoch(ep_ut)
        sun = sun_equatorial_geocentric(ep_tt)
        lha = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, sun["ra"])
        _, alt = equatorial_to_horizontal_north(lha, sun["dec"], lat_deg)
        target_alt = math.degrees(
            math.atan(1.0 / (shadow_factor + math.tan(math.radians(abs(lat_deg - sun["dec"])))))
        )
        return alt - target_alt

    steps = 36
    dt = (jd_end - transit_jd) / steps
    prev_jd = transit_jd
    prev_val = f_asr(prev_jd)
    for i in range(1, steps + 1):
        curr_jd = transit_jd + i * dt
        curr_val = f_asr(curr_jd)
        if prev_val >= 0.0 > curr_val:
            return find_root_brent(f_asr, prev_jd, curr_jd, tol=1e-8)
        prev_jd = curr_jd
        prev_val = curr_val
    return None


def _shift_jd(jd_ut: Optional[float], minutes: float) -> Optional[float]:
    return jd_ut + minutes / 1440.0 if jd_ut is not None else None


def calculate_prayer_times(
    target_date: date,
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    tz_name: str,
    fajr_angle: float = 20.0,
    isha_angle: float = 18.0,
    ihtiyath_minutes: float = 2.0,
    asr_method: Literal["shafi", "hanafi"] = "shafi",
    dhuha_angle: float = DEFAULT_DHUHA_ANGLE,
) -> PrayerTimesResponse:
    """Compute full daily prayer schedule using exact PyMeeus solar positions."""
    jd_start, jd_end = local_day_bounds_jd_ut(target_date, tz_name)
    rts = sun_rise_transit_set_for_date(target_date, lat_deg, lon_east_deg, elev_m, tz_name)
    dip_deg = dip_of_horizon_deg(elev_m)

    transit_jd = rts["transit_jd"]
    sunrise_raw_jd = rts["sunrise_jd"]
    sunset_raw_jd = rts["sunset_jd"]

    # Subuh (Fajr): sun center crosses -fajr_angle rising
    fajr_raw_jd = find_sun_altitude_crossing_jd_ut(
        jd_start,
        transit_jd if transit_jd is not None else jd_end,
        lat_deg,
        lon_east_deg,
        -fajr_angle,
        rising=True,
    )
    # Dhuha: sun center crosses +dhuha_angle rising
    dhuha_raw_jd = find_sun_altitude_crossing_jd_ut(
        sunrise_raw_jd if sunrise_raw_jd is not None else jd_start,
        transit_jd if transit_jd is not None else jd_end,
        lat_deg,
        lon_east_deg,
        dhuha_angle,
        rising=True,
    )
    # Ashar: shadow factor 1 (Shafi'i / Jumhur) or 2 (Hanafi)
    shadow_factor = 1 if asr_method == "shafi" else 2
    asr_raw_jd = (
        _find_asr_jd_ut(transit_jd, jd_end, lat_deg, lon_east_deg, shadow_factor)
        if transit_jd is not None
        else None
    )
    # Isya (Isha): sun center crosses -isha_angle setting
    isha_raw_jd = find_sun_altitude_crossing_jd_ut(
        transit_jd if transit_jd is not None else jd_start,
        jd_end,
        lat_deg,
        lon_east_deg,
        -isha_angle,
        rising=False,
    )

    # Apply ihtiyath (safety margin)
    fajr_jd = _shift_jd(fajr_raw_jd, ihtiyath_minutes)
    imsak_jd = _shift_jd(fajr_jd, -DEFAULT_IMSAK_OFFSET_MINUTES)
    # Conservative syuruq: subtract ihtiyath so Fajr ends before actual sunrise
    terbit_jd = _shift_jd(sunrise_raw_jd, -ihtiyath_minutes)
    dhuha_jd = _shift_jd(dhuha_raw_jd, ihtiyath_minutes)
    dzuhur_jd = _shift_jd(transit_jd, ihtiyath_minutes)
    asr_jd = _shift_jd(asr_raw_jd, ihtiyath_minutes)
    maghrib_jd = _shift_jd(sunset_raw_jd, ihtiyath_minutes)
    isha_jd = _shift_jd(isha_raw_jd, ihtiyath_minutes)

    # Solar declination & EoT at local solar noon (transit)
    ref_jd = transit_jd if transit_jd is not None else 0.5 * (jd_start + jd_end)
    ref_tt, _ = ut_epoch_to_tt_epoch(Epoch(ref_jd))
    sun_ref = sun_equatorial_geocentric(ref_tt)
    eot_min = equation_of_time_minutes(ref_tt)

    def _tv(jd: Optional[float]):
        return make_time_value_from_jd_ut(jd, tz_name) if jd is not None else None

    times_map = {
        "imsak": _tv(imsak_jd),
        "subuh": _tv(fajr_jd),
        "terbit": _tv(terbit_jd),
        "dhuha": _tv(dhuha_jd),
        "dzuhur": _tv(dzuhur_jd),
        "ashar": _tv(asr_jd),
        "maghrib": _tv(maghrib_jd),
        "isya": _tv(isha_jd),
    }

    schedule = [
        PrayerTimeEntry(name="Imsak", time=times_map["imsak"], note=f"-{int(DEFAULT_IMSAK_OFFSET_MINUTES)} menit dari Subuh"),
        PrayerTimeEntry(name="Subuh", time=times_map["subuh"], note=f"Sudut fajar -{fajr_angle}° + ihtiyath {ihtiyath_minutes} menit"),
        PrayerTimeEntry(name="Terbit (Syuruq)", time=times_map["terbit"], note=f"Tepi atas + refraksi + dip - ihtiyath {ihtiyath_minutes} menit"),
        PrayerTimeEntry(name="Dhuha", time=times_map["dhuha"], note=f"Tinggi matahari {dhuha_angle}° + ihtiyath {ihtiyath_minutes} menit"),
        PrayerTimeEntry(name="Dzuhur", time=times_map["dzuhur"], note=f"Transit (istiwa') + ihtiyath {ihtiyath_minutes} menit"),
        PrayerTimeEntry(name="Ashar", time=times_map["ashar"], note=f"Rasio bayangan {shadow_factor} ({asr_method}) + ihtiyath {ihtiyath_minutes} menit"),
        PrayerTimeEntry(name="Maghrib", time=times_map["maghrib"], note=f"Ghurub (dip {dip_deg * 60.0:.2f}') + ihtiyath {ihtiyath_minutes} menit"),
        PrayerTimeEntry(name="Isya", time=times_map["isya"], note=f"Sudut syafaq -{isha_angle}° + ihtiyath {ihtiyath_minutes} menit"),
    ]

    return PrayerTimesResponse(
        date=target_date.isoformat(),
        location=LocationInfo(
            latitude=lat_deg,
            longitude=lon_east_deg,
            elevation_m=elev_m,
            timezone=tz_name,
        ),
        parameters=PrayerTimesParameters(
            fajr_angle=fajr_angle,
            isha_angle=isha_angle,
            dhuha_angle=dhuha_angle,
            ihtiyath_minutes=ihtiyath_minutes,
            asr_method=asr_method,
            dip_arcmin=round(dip_deg * 60.0, 3),
        ),
        equation_of_time_minutes=round(eot_min, 4),
        sun_declination=make_angle_value(sun_ref["dec"]),
        times=times_map,
        schedule=schedule,
    )
