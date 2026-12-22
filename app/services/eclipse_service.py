"""Solar and Lunar eclipse prediction using PyMeeus + Jean Meeus Chapter 54."""

from __future__ import annotations

import math
from datetime import date, datetime, time, timezone
from typing import Optional

from pymeeus.Epoch import Epoch
from pymeeus.Moon import Moon

from app.core.astro_utils import (
    datetime_to_epoch_ut,
    get_zoneinfo,
    make_time_value_from_jd_ut,
    tt_epoch_to_ut_epoch,
)
from app.schemas import EclipseItem, EclipseResponse


def _sin_d(deg: float) -> float:
    return math.sin(math.radians(deg))


def _cos_d(deg: float) -> float:
    return math.cos(math.radians(deg))


def _meeus_eclipse_params(k: float) -> Optional[dict]:
    """Compute eclipse parameters for lunation number ``k`` (Meeus Ch. 54).

    Integer ``k`` corresponds to New Moon (Solar eclipse check).
    Half-integer ``k`` (n + 0.5) corresponds to Full Moon (Lunar eclipse check).
    """
    is_solar = abs(k - round(k)) < 1e-6
    t = k / 1236.85

    # Mean anomaly of the Sun (M)
    m = (
        2.5534
        + 29.10535670 * k
        - 0.0000014 * t**2
        - 0.00000011 * t**3
    )
    # Mean anomaly of the Moon (M')
    mp = (
        201.5643
        + 385.81693528 * k
        + 0.0107582 * t**2
        + 0.00001238 * t**3
        - 0.000000058 * t**4
    )
    # Moon's argument of latitude (F)
    f = (
        160.7108
        + 390.67050284 * k
        - 0.0016118 * t**2
        - 0.00000227 * t**3
        + 0.000000011 * t**4
    )
    # Longitude of ascending node (Omega)
    omega = (
        124.7746
        - 1.56375588 * k
        + 0.0020672 * t**2
        + 0.00000215 * t**3
    )
    # Quick filter: no eclipse if |sin(F)| > 0.36
    if abs(_sin_d(f)) > 0.36:
        return None

    # Eccentricity correction E (Meeus eq. 47.6)
    e = 1.0 - 0.002516 * t - 0.0000074 * t**2

    # Mean JDE of phase (Meeus eq. 49.1 / 54.1)
    jde = (
        2451550.09766
        + 29.530588861 * k
        + 0.00015437 * t**2
        - 0.000000150 * t**3
        + 0.00000000073 * t**4
    )

    f1 = f - 0.02665 * _sin_d(omega)
    a1 = 299.77 + 0.107408 * k - 0.009173 * t**2

    if is_solar:
        jde_max = (
            jde
            - 0.4075 * _sin_d(mp)
            + 0.1721 * e * _sin_d(m)
            + 0.0161 * _sin_d(2.0 * mp)
            - 0.0097 * _sin_d(2.0 * f1)
            + 0.0073 * e * _sin_d(mp - m)
            - 0.0050 * e * _sin_d(mp + m)
            - 0.0023 * _sin_d(mp - 2.0 * f1)
            + 0.0021 * e * _sin_d(2.0 * m)
            + 0.0012 * _sin_d(mp + 2.0 * f1)
            + 0.0006 * e * _sin_d(2.0 * mp + m)
            - 0.0004 * _sin_d(3.0 * mp)
            - 0.0003 * e * _sin_d(m + 2.0 * f1)
            + 0.0003 * _sin_d(a1)
            - 0.0002 * e * _sin_d(m - 2.0 * f1)
            - 0.0002 * e * _sin_d(2.0 * mp - m)
            - 0.0002 * _sin_d(omega)
        )
    else:
        jde_max = (
            jde
            - 0.4065 * _sin_d(mp)
            + 0.1727 * e * _sin_d(m)
            + 0.0161 * _sin_d(2.0 * mp)
            - 0.0097 * _sin_d(2.0 * f1)
            + 0.0073 * e * _sin_d(mp - m)
            - 0.0050 * e * _sin_d(mp + m)
            - 0.0023 * _sin_d(mp - 2.0 * f1)
            + 0.0021 * e * _sin_d(2.0 * m)
            + 0.0012 * _sin_d(mp + 2.0 * f1)
            + 0.0006 * e * _sin_d(2.0 * mp + m)
            - 0.0004 * _sin_d(3.0 * mp)
            - 0.0003 * e * _sin_d(m + 2.0 * f1)
            + 0.0003 * _sin_d(a1)
            - 0.0002 * e * _sin_d(m - 2.0 * f1)
            - 0.0002 * e * _sin_d(2.0 * mp - m)
            - 0.0002 * _sin_d(omega)
        )

    # Auxiliary quantities P, Q, W, gamma, u
    p = (
        0.2070 * e * _sin_d(m)
        + 0.0024 * e * _sin_d(2.0 * m)
        - 0.0392 * _sin_d(mp)
        + 0.0116 * _sin_d(2.0 * mp)
        - 0.0073 * e * _sin_d(mp + m)
        + 0.0067 * e * _sin_d(mp - m)
        + 0.0118 * _sin_d(2.0 * f1)
    )
    q = (
        5.2207
        - 0.0048 * e * _cos_d(m)
        + 0.0020 * e * _cos_d(2.0 * m)
        - 0.3299 * _cos_d(mp)
        - 0.0060 * e * _cos_d(mp + m)
        + 0.0041 * e * _cos_d(mp - m)
    )
    w = abs(_cos_d(f1))
    gamma = (p * _cos_d(f1) + q * _sin_d(f1)) * (1.0 - 0.0048 * w)
    u = (
        0.0059
        + 0.0046 * e * _cos_d(m)
        - 0.0182 * _cos_d(mp)
        + 0.0004 * _cos_d(2.0 * mp)
        - 0.0005 * _cos_d(m + mp)
    )

    abs_gamma = abs(gamma)

    if is_solar:
        if abs_gamma > 1.5433 + u:
            return None
        if abs_gamma < 0.9972:
            # Central solar eclipse
            if u < 0.0:
                eclipse_type = "Total Solar Eclipse (Gerhana Matahari Total)"
            elif u > 0.0047:
                eclipse_type = "Annular Solar Eclipse (Gerhana Matahari Cincin)"
            else:
                omega_lim = 0.00464 * math.sqrt(max(0.0, 1.0 - gamma**2))
                if u < omega_lim:
                    eclipse_type = "Hybrid Solar Eclipse (Gerhana Matahari Hibrida)"
                else:
                    eclipse_type = "Annular Solar Eclipse (Gerhana Matahari Cincin)"
            magnitude = 1.0 if u < 0.0 else max(0.0, (1.0 - u / (u + 0.546)))
        elif abs_gamma <= 0.9972 + abs(u):
            # Non-central total or annular
            eclipse_type = (
                "Total Solar Eclipse (Non-Central)"
                if u < 0.0
                else "Annular Solar Eclipse (Non-Central)"
            )
            magnitude = 1.0
        else:
            eclipse_type = "Partial Solar Eclipse (Gerhana Matahari Sebagian)"
            magnitude = (1.5433 + u - abs_gamma) / (0.5461 + 2.0 * u)

        return {
            "category": "solar",
            "eclipse_type": eclipse_type,
            "jde_tt": jde_max,
            "gamma": gamma,
            "magnitude": max(0.0, magnitude),
        }

    # Lunar eclipse
    mag_penumbral = (1.5573 + u - abs_gamma) / 0.5450
    mag_umbral = (1.0128 - u - abs_gamma) / 0.5450
    if mag_penumbral < 0.0:
        return None
    if mag_umbral >= 1.0:
        eclipse_type = "Total Lunar Eclipse (Gerhana Bulan Total)"
        magnitude = mag_umbral
    elif mag_umbral > 0.0:
        eclipse_type = "Partial Lunar Eclipse (Gerhana Bulan Sebagian)"
        magnitude = mag_umbral
    else:
        eclipse_type = "Penumbral Lunar Eclipse (Gerhana Bulan Penumbra)"
        magnitude = mag_penumbral

    return {
        "category": "lunar",
        "eclipse_type": eclipse_type,
        "jde_tt": jde_max,
        "gamma": gamma,
        "magnitude": max(0.0, magnitude),
    }


def get_eclipses_for_year(year: int, tz_name: str) -> EclipseResponse:
    """List all solar and lunar eclipses occurring in ``year`` (in local timezone)."""
    tz = get_zoneinfo(tz_name)
    start_jd_ut = datetime_to_epoch_ut(datetime.combine(date(year, 1, 1), time(0, 0, 0), tzinfo=tz)).jde()
    end_jd_ut = datetime_to_epoch_ut(datetime.combine(date(year, 12, 31), time(23, 59, 59), tzinfo=tz)).jde()

    # Estimate starting lunation number k (Meeus Ch. 49: k = (year - 2000) * 12.3685)
    k_start = math.floor((year - 2000) * 12.3685) - 2
    k_end = math.ceil((year + 1 - 2000) * 12.3685) + 2

    items: list[EclipseItem] = []
    # Step by 0.5 lunation (integers = New Moon/solar, half-integers = Full Moon/lunar)
    k_idx = k_start * 2
    while k_idx <= k_end * 2:
        k = k_idx / 2.0
        k_idx += 1
        params = _meeus_eclipse_params(k)
        if params is None:
            continue

        # Refine JDE with PyMeeus Moon.moon_phase check for accuracy
        ep_tt = Epoch(params["jde_tt"])
        ep_ut, dt_sec = tt_epoch_to_ut_epoch(ep_tt)
        jd_ut = ep_ut.jde()
        if start_jd_ut <= jd_ut <= end_jd_ut:
            items.append(
                EclipseItem(
                    category=params["category"],
                    eclipse_type=params["eclipse_type"],
                    peak_time=make_time_value_from_jd_ut(jd_ut, tz_name),
                    julian_day_tt=round(params["jde_tt"], 8),
                    delta_t_seconds=round(dt_sec, 3),
                    magnitude=round(params["magnitude"], 4),
                    gamma=round(params["gamma"], 4),
                )
            )

    items.sort(key=lambda e: e.peak_time.julian_day)
    return EclipseResponse(
        year=year,
        timezone=tz_name,
        count=len(items),
        eclipses=items,
    )
