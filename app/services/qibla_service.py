"""Qibla direction, distance (spherical & Vincenty WGS84), and daily Rashdul Qibla."""

from __future__ import annotations

import math
from datetime import date
from typing import Optional

from pymeeus.Epoch import Epoch

from app.core.astro_utils import (
    equatorial_to_horizontal_north,
    find_root_brent,
    local_day_bounds_jd_ut,
    local_hour_angle_deg,
    make_angle_value,
    make_time_value_from_jd_ut,
    normalize_deg_180,
    normalize_deg_360,
    sun_equatorial_geocentric,
    ut_epoch_to_tt_epoch,
)
from app.core.config import (
    EARTH_EQUATORIAL_RADIUS_KM,
    EARTH_FLATTENING,
    EARTH_MEAN_RADIUS_KM,
    EARTH_POLAR_RADIUS_KM,
    KAABAH_LAT,
    KAABAH_LON,
)
from app.schemas import LocationInfo, QiblaResponse, RashdulQiblaEvent
from app.services.sun_service import sun_rise_transit_set_for_date


def _spherical_qibla_azimuth_and_distance(
    lat_deg: float, lon_deg: float, target_lat: float = KAABAH_LAT, target_lon: float = KAABAH_LON
) -> tuple[float, float]:
    """Compute initial great-circle bearing (UTSB, clockwise from North) and spherical distance (km)."""
    phi1 = math.radians(lat_deg)
    phi2 = math.radians(target_lat)
    dlon = math.radians(target_lon - lon_deg)

    x = math.sin(dlon) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlon)
    azimuth = normalize_deg_360(math.degrees(math.atan2(x, y)))

    cos_c = math.sin(phi1) * math.sin(phi2) + math.cos(phi1) * math.cos(phi2) * math.cos(dlon)
    cos_c = max(-1.0, min(1.0, cos_c))
    distance_km = math.acos(cos_c) * EARTH_MEAN_RADIUS_KM
    return azimuth, distance_km


def _vincenty_distance_km(
    lat1_deg: float, lon1_deg: float, lat2_deg: float, lon2_deg: float
) -> float:
    """Compute ellipsoidal geodesic distance (km) on WGS84 using Vincenty's inverse formula."""
    if abs(lat1_deg - lat2_deg) < 1e-12 and abs(lon1_deg - lon2_deg) < 1e-12:
        return 0.0

    a = EARTH_EQUATORIAL_RADIUS_KM
    b = EARTH_POLAR_RADIUS_KM
    f = EARTH_FLATTENING

    u1 = math.atan((1.0 - f) * math.tan(math.radians(lat1_deg)))
    u2 = math.atan((1.0 - f) * math.tan(math.radians(lat2_deg)))
    l_rad = math.radians(lon2_deg - lon1_deg)
    lam = l_rad

    sin_u1, cos_u1 = math.sin(u1), math.cos(u1)
    sin_u2, cos_u2 = math.sin(u2), math.cos(u2)

    for _ in range(100):
        sin_lam = math.sin(lam)
        cos_lam = math.cos(lam)
        sin_sigma = math.sqrt(
            (cos_u2 * sin_lam) ** 2
            + (cos_u1 * sin_u2 - sin_u1 * cos_u2 * cos_lam) ** 2
        )
        if sin_sigma == 0.0:
            return 0.0
        cos_sigma = sin_u1 * sin_u2 + cos_u1 * cos_u2 * cos_lam
        sigma = math.atan2(sin_sigma, cos_sigma)
        sin_alpha = cos_u1 * cos_u2 * sin_lam / sin_sigma
        cos2_alpha = 1.0 - sin_alpha**2
        if cos2_alpha == 0.0:
            cos_2sigma_m = 0.0
        else:
            cos_2sigma_m = cos_sigma - 2.0 * sin_u1 * sin_u2 / cos2_alpha
        c = f / 16.0 * cos2_alpha * (4.0 + f * (4.0 - 3.0 * cos2_alpha))
        lam_prev = lam
        lam = l_rad + (1.0 - c) * f * sin_alpha * (
            sigma
            + c * sin_sigma * (cos_2sigma_m + c * cos_sigma * (-1.0 + 2.0 * cos_2sigma_m**2))
        )
        if abs(lam - lam_prev) < 1e-12:
            break

    u2_sq = cos2_alpha * (a**2 - b**2) / (b**2)
    big_a = 1.0 + u2_sq / 16384.0 * (4096.0 + u2_sq * (-768.0 + u2_sq * (320.0 - 175.0 * u2_sq)))
    big_b = u2_sq / 1024.0 * (256.0 + u2_sq * (-128.0 + u2_sq * (74.0 - 47.0 * u2_sq)))
    delta_sigma = (
        big_b
        * sin_sigma
        * (
            cos_2sigma_m
            + big_b
            / 4.0
            * (
                cos_sigma * (-1.0 + 2.0 * cos_2sigma_m**2)
                - big_b
                / 6.0
                * cos_2sigma_m
                * (-3.0 + 4.0 * sin_sigma**2)
                * (-3.0 + 4.0 * cos_2sigma_m**2)
            )
        )
    )
    return b * big_a * (sigma - delta_sigma)


def _direction_from_west_or_east(az_utsb: float) -> tuple[float, str]:
    """Return angle measured from West toward North (positive) or South (negative), plus Indonesian text."""
    # For azimuth in [180, 360) (western hemisphere, e.g. Indonesia -> 295.15°)
    # Angle from West (270°) toward North is az - 270° (+25.15° B-U)
    if 180.0 <= az_utsb <= 360.0:
        from_west = az_utsb - 270.0
        if from_west >= 0.0:
            desc = f"{from_west:.2f}° dari Barat ke Utara (B-U)"
        else:
            desc = f"{abs(from_west):.2f}° dari Barat ke Selatan (B-S)"
        return from_west, desc
    # Eastern hemisphere (e.g., Americas/West Africa)
    from_east = 90.0 - az_utsb
    if from_east >= 0.0:
        desc = f"{from_east:.2f}° dari Timur ke Utara (T-U)"
    else:
        desc = f"{abs(from_east):.2f}° dari Timur ke Selatan (T-S)"
    # Still return signed offset from West (270°) normalized for numeric consistency
    return normalize_deg_180(az_utsb - 270.0), desc


def _find_rashdul_qibla_events(
    target_date: date,
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    tz_name: str,
    qibla_az: float,
) -> tuple[bool, list[RashdulQiblaEvent]]:
    """Find daily Rashdul Qibla (shadow alignment with Qibla direction) during daylight."""
    rts = sun_rise_transit_set_for_date(target_date, lat_deg, lon_east_deg, elev_m, tz_name)
    sunrise_jd = rts["sunrise_jd"]
    sunset_jd = rts["sunset_jd"]
    events: list[RashdulQiblaEvent] = []

    if sunrise_jd is None or sunset_jd is None:
        return False, events

    # Check if Sun declination is near Ka'bah latitude (Rashdul Qibla Akbar / Istiqbal Kiblat)
    ep_mid_tt, _ = ut_epoch_to_tt_epoch(Epoch(0.5 * (sunrise_jd + sunset_jd)))
    sun_mid = sun_equatorial_geocentric(ep_mid_tt)
    is_annual_global = abs(sun_mid["dec"] - KAABAH_LAT) <= 0.35

    # Targets: Sun azimuth == qibla_az (shadow points away from Ka'bah)
    #          OR Sun azimuth == qibla_az + 180° (shadow points directly toward Ka'bah)
    targets = [
        (qibla_az, "menghadap_kiblat", "Matahari searah kiblat — bayang-bayang tongkat berlawanan arah kiblat (memanjang dari arah Ka'bah)."),
        (normalize_deg_360(qibla_az + 180.0), "membelakangi_kiblat", "Matahari membelakangi kiblat — bayang-bayang tongkat mengarah tepat ke Ka'bah."),
    ]

    steps = 72
    dt = (sunset_jd - sunrise_jd) / steps

    for target_az, ev_type, ev_desc in targets:
        def f_az(jd: float) -> float:
            ep_ut = Epoch(jd)
            ep_tt, _ = ut_epoch_to_tt_epoch(ep_ut)
            sun = sun_equatorial_geocentric(ep_tt)
            lha = local_hour_angle_deg(ep_ut, ep_tt, lon_east_deg, sun["ra"])
            az, _alt = equatorial_to_horizontal_north(lha, sun["dec"], lat_deg)
            return normalize_deg_180(az - target_az)

        prev_jd = sunrise_jd
        prev_val = f_az(prev_jd)
        for i in range(1, steps + 1):
            curr_jd = sunrise_jd + i * dt
            curr_val = f_az(curr_jd)
            # Only treat real continuous crossings (ignore ±180° wrap jump)
            if abs(curr_val - prev_val) < 90.0 and (
                (prev_val < 0.0 <= curr_val) or (prev_val > 0.0 >= curr_val)
            ):
                root = find_root_brent(f_az, prev_jd, curr_jd, tol=1e-8)
                if root is not None:
                    ep_u = Epoch(root)
                    ep_t, _ = ut_epoch_to_tt_epoch(ep_u)
                    sun = sun_equatorial_geocentric(ep_t)
                    lha = local_hour_angle_deg(ep_u, ep_t, lon_east_deg, sun["ra"])
                    az, alt = equatorial_to_horizontal_north(lha, sun["dec"], lat_deg)
                    if alt > 0.5:  # Sun clearly above horizon
                        shadow_dir = normalize_deg_360(az + 180.0)
                        events.append(
                            RashdulQiblaEvent(
                                type=ev_type,
                                description=ev_desc,
                                time=make_time_value_from_jd_ut(root, tz_name),
                                sun_azimuth=make_angle_value(az),
                                sun_altitude=make_angle_value(alt),
                                shadow_direction=make_angle_value(shadow_dir),
                            )
                        )
            prev_jd = curr_jd
            prev_val = curr_val

    events.sort(key=lambda e: e.time.julian_day)
    return is_annual_global, events


def calculate_qibla(
    lat_deg: float,
    lon_east_deg: float,
    elev_m: float,
    target_date: date,
    tz_name: str,
) -> QiblaResponse:
    """Calculate Qibla direction, distance to Ka'bah, and daily Rashdul Qibla events."""
    az_utsb, dist_spherical = _spherical_qibla_azimuth_and_distance(lat_deg, lon_east_deg)
    dist_vincenty = _vincenty_distance_km(lat_deg, lon_east_deg, KAABAH_LAT, KAABAH_LON)
    from_west_deg, desc = _direction_from_west_or_east(az_utsb)
    is_global, rashdul_events = _find_rashdul_qibla_events(
        target_date, lat_deg, lon_east_deg, elev_m, tz_name, az_utsb
    )

    return QiblaResponse(
        location=LocationInfo(
            latitude=lat_deg,
            longitude=lon_east_deg,
            elevation_m=elev_m,
            timezone=tz_name,
        ),
        kaabah={"latitude": KAABAH_LAT, "longitude": KAABAH_LON},
        date=target_date.isoformat(),
        azimuth_from_north_utsb=make_angle_value(az_utsb),
        direction_from_west_to_north=make_angle_value(from_west_deg),
        compass_description=desc,
        distance_km_spherical=round(dist_spherical, 3),
        distance_km_vincenty=round(dist_vincenty, 3),
        is_annual_istiqbal_kiblat=is_global,
        rashdul_qibla_events=rashdul_events,
    )
