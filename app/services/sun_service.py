"""Solar ephemeris, position, and sunrise/transit/sunset calculations via PyMeeus."""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Optional

from pymeeus.Epoch import Epoch

from app.core.astro_utils import (
    bennett_refraction_deg,
    datetime_to_epoch_ut,
    dip_of_horizon_deg,
    equatorial_to_horizontal_north,
    equation_of_time_minutes,
    find_root_brent,
    local_day_bounds_jd_ut,
    local_hour_angle_deg,
    make_angle_value,
    make_ra_value,
    make_time_value_from_jd_ut,
    normalize_deg_180,
    sun_equatorial_geocentric,
    ut_epoch_to_tt_epoch,
)
from app.core.config import (
    STANDARD_REFRACTION_ARCMIN,
    SUN_SEMIDIAMETER_1AU_ARCSEC,
)
from app.schemas import LocationInfo, SunPositionData, SunPositionResponse


def sun_semidiameter_deg(radius_au: float) -> float:
    """Compute apparent solar angular semi-diameter in degrees."""
    return (SUN_SEMIDIAMETER_1AU_ARCSEC / 3600.0) / radius_au


def sun_horizontal_at_jd_ut(
    jd_ut: float, lat_deg: float, lon_east_deg: float, elev_m: float = 0.0
) -> dict[str, float]:
    """Compute geocentric & horizontal solar coordinates at a given Julian Day (UT)."""
    ep_ut = Epoch(jd_ut)
    ep_tt, dt_sec = ut_epoch_to_tt_epoch(ep_ut)
    sun = sun_equatorial_geocentric(ep_tt)
    lha = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, sun["ra"])
    az, alt_haqiqi = equatorial_to_horizontal_north(lha, sun["dec"], lat_deg)
    dip_deg = dip_of_horizon_deg(elev_m)
    ref_deg = bennett_refraction_deg(alt_haqiqi)
    alt_mari = alt_haqiqi + ref_deg + dip_deg
    eot_min = equation_of_time_minutes(ep_tt)
    sd_deg = sun_semidiameter_deg(sun["r_au"])
    return {
        **sun,
        "lha": lha,
        "az": az,
        "alt_haqiqi": alt_haqiqi,
        "alt_mari": alt_mari,
        "refraction_deg": ref_deg,
        "dip_deg": dip_deg,
        "eot_min": eot_min,
        "sd_deg": sd_deg,
        "delta_t": dt_sec,
    }


def _find_solar_transit_jd_ut(
    jd_start_ut: float, jd_end_ut: float, lon_east_deg: float
) -> Optional[float]:
    """Find Julian Day (UT) of solar upper meridian transit within [jd_start_ut, jd_end_ut]."""
    # Estimate transit using longitude: roughly 12:00 LMT
    jd_est = jd_start_ut + 0.5
    steps = 48
    dt = (jd_end_ut - jd_start_ut) / steps
    prev_jd = jd_start_ut
    prev_lha = local_hour_angle_deg(
        Epoch(prev_jd),
        ut_epoch_to_tt_epoch(Epoch(prev_jd))[0],
        lon_east_deg,
        sun_equatorial_geocentric(ut_epoch_to_tt_epoch(Epoch(prev_jd))[0])["ra"],
    )
    for i in range(1, steps + 1):
        curr_jd = jd_start_ut + i * dt
        ep_ut = Epoch(curr_jd)
        ep_tt, _ = ut_epoch_to_tt_epoch(ep_ut)
        ra = sun_equatorial_geocentric(ep_tt)["ra"]
        curr_lha = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, ra)
        # Crossing from negative (East) to positive (West) near 0°
        if prev_lha < 0.0 <= curr_lha and (curr_lha - prev_lha) < 180.0:
            def f_lha(jd: float) -> float:
                e_u = Epoch(jd)
                e_t, _ = ut_epoch_to_tt_epoch(e_u)
                r = sun_equatorial_geocentric(e_t)["ra"]
                return local_hour_angle_deg(e_u, e_t, lon_east_deg, r)

            root = find_root_brent(f_lha, prev_jd, curr_jd, tol=1e-8)
            if root is not None:
                return root
        prev_jd = curr_jd
        prev_lha = curr_lha
    return jd_est if jd_start_ut <= jd_est <= jd_end_ut else None


def find_sun_altitude_crossing_jd_ut(
    jd_start_ut: float,
    jd_end_ut: float,
    lat_deg: float,
    lon_east_deg: float,
    target_alt_deg: float,
    rising: bool,
    steps: int = 48,
) -> Optional[float]:
    """Find JD (UT) where solar true (haqiqi) altitude crosses ``target_alt_deg``.

    Uses exact PyMeeus positions and bracketed root finding so there is no
    approximation error from assuming constant declination over the day.
    """
    dt = (jd_end_ut - jd_start_ut) / steps

    def f_alt(jd: float) -> float:
        ep_ut = Epoch(jd)
        ep_tt, _ = ut_epoch_to_tt_epoch(ep_ut)
        sun = sun_equatorial_geocentric(ep_tt)
        lha = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, sun["ra"])
        _, alt = equatorial_to_horizontal_north(lha, sun["dec"], lat_deg)
        return alt - target_alt_deg

    prev_jd = jd_start_ut
    prev_val = f_alt(prev_jd)
    for i in range(1, steps + 1):
        curr_jd = jd_start_ut + i * dt
        curr_val = f_alt(curr_jd)
        if rising and prev_val <= 0.0 < curr_val:
            return find_root_brent(f_alt, prev_jd, curr_jd, tol=1e-8)
        if (not rising) and prev_val >= 0.0 > curr_val:
            return find_root_brent(f_alt, prev_jd, curr_jd, tol=1e-8)
        prev_jd = curr_jd
        prev_val = curr_val
    return None


def sun_rise_transit_set_for_date(
    target_date: date,
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    tz_name: str,
) -> dict[str, Optional[float]]:
    """Compute exact sunrise, solar transit, and sunset (ghurub) JD (UT) for a local date.

    Includes standard refraction (34'), actual solar semi-diameter, and horizon dip
    (1.76' * sqrt(elev_m)).
    """
    jd_start, jd_end = local_day_bounds_jd_ut(target_date, tz_name)
    ep_mid = Epoch(0.5 * (jd_start + jd_end))
    ep_mid_tt, _ = ut_epoch_to_tt_epoch(ep_mid)
    sun_mid = sun_equatorial_geocentric(ep_mid_tt)
    sd_deg = sun_semidiameter_deg(sun_mid["r_au"])
    dip_deg = dip_of_horizon_deg(elev_m)
    ref_deg = STANDARD_REFRACTION_ARCMIN / 60.0
    # True altitude of Sun center when upper limb touches depressed apparent horizon
    h0_deg = -(sd_deg + ref_deg + dip_deg)

    transit_jd = _find_solar_transit_jd_ut(jd_start, jd_end, lon_east_deg)
    sunrise_jd = find_sun_altitude_crossing_jd_ut(
        jd_start, jd_end, lat_deg, lon_east_deg, h0_deg, rising=True
    )
    sunset_jd = find_sun_altitude_crossing_jd_ut(
        jd_start, jd_end, lat_deg, lon_east_deg, h0_deg, rising=False
    )
    return {
        "sunrise_jd": sunrise_jd,
        "transit_jd": transit_jd,
        "sunset_jd": sunset_jd,
        "h0_deg": h0_deg,
        "dip_deg": dip_deg,
        "sd_deg": sd_deg,
    }


def get_sun_position(
    dt_local: datetime,
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    tz_name: str,
) -> SunPositionResponse:
    """Build complete solar ephemeris response for a local datetime and location."""
    ep_ut = datetime_to_epoch_ut(dt_local)
    jd_ut = ep_ut.jde()
    data = sun_horizontal_at_jd_ut(jd_ut, lat_deg, lon_east_deg, elev_m)
    rts = sun_rise_transit_set_for_date(dt_local.date(), lat_deg, lon_east_deg, elev_m, tz_name)

    from app.core.astro_utils import format_minutes_dms

    return SunPositionResponse(
        timestamp=make_time_value_from_jd_ut(jd_ut, tz_name),
        location=LocationInfo(
            latitude=lat_deg,
            longitude=lon_east_deg,
            elevation_m=elev_m,
            timezone=tz_name,
        ),
        delta_t_seconds=round(data["delta_t"], 3),
        sun=SunPositionData(
            right_ascension=make_ra_value(data["ra"]),
            declination=make_angle_value(data["dec"]),
            apparent_longitude=make_angle_value(data["lon"]),
            apparent_latitude=make_angle_value(data["lat"]),
            equation_of_time_minutes=round(data["eot_min"], 4),
            equation_of_time_dms=format_minutes_dms(data["eot_min"]),
            semi_diameter=make_angle_value(data["sd_deg"]),
            distance_au=round(data["r_au"], 8),
            azimuth=make_angle_value(data["az"]),
            altitude_haqiqi=make_angle_value(data["alt_haqiqi"]),
            altitude_mari=make_angle_value(data["alt_mari"]),
            refraction_arcmin=round(data["refraction_deg"] * 60.0, 3),
            dip_arcmin=round(data["dip_deg"] * 60.0, 3),
            sunrise=make_time_value_from_jd_ut(rts["sunrise_jd"], tz_name)
            if rts["sunrise_jd"] is not None
            else None,
            transit=make_time_value_from_jd_ut(rts["transit_jd"], tz_name)
            if rts["transit_jd"] is not None
            else None,
            sunset=make_time_value_from_jd_ut(rts["sunset_jd"], tz_name)
            if rts["sunset_jd"] is not None
            else None,
        ),
    )
