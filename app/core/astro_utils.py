"""Core astronomical helpers built purely on PyMeeus and standard math/zoneinfo."""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta, timezone
from importlib.metadata import version as pkg_version
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pymeeus import Coordinates
from pymeeus.Angle import Angle
from pymeeus.Epoch import Epoch
from pymeeus.Moon import Moon
from pymeeus.Sun import Sun

from app.core.config import (
    DIP_COEFFICIENT_ARCMIN,
    INDONESIAN_WEEKDAYS,
)
from app.schemas import AngleValue, RightAscensionValue, TimeValue

# 1 AU in km (IAU 2012 exact definition)
AU_KM = 149_597_870.7


def get_pymeeus_version() -> str:
    """Return installed PyMeeus package version."""
    try:
        return pkg_version("pymeeus")
    except Exception:
        return "unknown"


def get_zoneinfo(tz_name: str) -> ZoneInfo:
    """Validate and return a ZoneInfo object."""
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Timezone IANA tidak valid: '{tz_name}'") from exc


def parse_local_datetime(dt_str: str, tz_name: str) -> datetime:
    """Parse an ISO datetime/date string and return a timezone-aware datetime.

    If the string includes an explicit offset (e.g., Z or +07:00), it is converted
    to ``tz_name``. If naive, it is interpreted as local time in ``tz_name``.
    """
    tz = get_zoneinfo(tz_name)
    cleaned = dt_str.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"Format datetime tidak valid: '{dt_str}'. Gunakan ISO 8601 seperti '2026-12-22T18:00:00'."
        ) from exc

    if dt.tzinfo is None:
        return dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def parse_date(date_str: str) -> date:
    """Parse YYYY-MM-DD date string."""
    try:
        return date.fromisoformat(date_str.strip())
    except ValueError as exc:
        raise ValueError(
            f"Format tanggal tidak valid: '{date_str}'. Gunakan format YYYY-MM-DD."
        ) from exc


def delta_t_seconds(year: int, month: int) -> float:
    """Return Delta T = TT - UT in seconds using PyMeeus' polynomial model."""
    return float(Epoch.tt2ut(year, month))


def datetime_to_epoch_ut(dt: datetime) -> Epoch:
    """Convert any timezone-aware datetime to a PyMeeus Epoch in UT/UTC."""
    utc_dt = dt.astimezone(timezone.utc)
    day_fraction = (
        utc_dt.day
        + (
            utc_dt.hour
            + (utc_dt.minute + (utc_dt.second + utc_dt.microsecond / 1_000_000.0) / 60.0)
            / 60.0
        )
        / 24.0
    )
    return Epoch(utc_dt.year, utc_dt.month, day_fraction)


def epoch_ut_to_datetime_utc(epoch_ut: Epoch) -> datetime:
    """Convert a PyMeeus Epoch (UT) to a timezone-aware UTC datetime."""
    year, month, day, hour, minute, sec = epoch_ut.get_full_date()
    whole_sec = int(math.floor(sec))
    microsec = int(round((sec - whole_sec) * 1_000_000.0))
    if microsec >= 1_000_000:
        whole_sec += 1
        microsec -= 1_000_000
    base = datetime(int(year), int(month), int(day), int(hour), int(minute), 0, tzinfo=timezone.utc)
    return base + timedelta(seconds=whole_sec, microseconds=microsec)


def jd_ut_to_epoch_ut(jd_ut: float) -> Epoch:
    """Create a PyMeeus Epoch from a Julian Day (UT)."""
    return Epoch(float(jd_ut))


def ut_epoch_to_tt_epoch(epoch_ut: Epoch) -> tuple[Epoch, float]:
    """Convert an Epoch in UT to Dynamical Time (TT/TD).

    Returns (epoch_tt, delta_t_seconds).
    """
    year, month, _day = epoch_ut.get_date()
    dt_sec = delta_t_seconds(int(year), int(month))
    epoch_tt = Epoch(epoch_ut.jde() + dt_sec / 86400.0)
    return epoch_tt, dt_sec


def tt_epoch_to_ut_epoch(epoch_tt: Epoch) -> tuple[Epoch, float]:
    """Convert an Epoch in Dynamical Time (TT/TD) to UT.

    Returns (epoch_ut, delta_t_seconds).
    """
    year, month, _day = epoch_tt.get_date()
    dt_sec = delta_t_seconds(int(year), int(month))
    epoch_ut = Epoch(epoch_tt.jde() - dt_sec / 86400.0)
    return epoch_ut, dt_sec


def make_time_value_from_jd_ut(jd_ut: float, tz_name: str) -> TimeValue:
    """Build a TimeValue schema object from a Julian Day (UT)."""
    tz = get_zoneinfo(tz_name)
    dt_utc = epoch_ut_to_datetime_utc(Epoch(jd_ut))
    dt_local = dt_utc.astimezone(tz)
    return TimeValue(
        iso_local=dt_local.isoformat(),
        time_local=dt_local.strftime("%H:%M:%S"),
        date_local=dt_local.strftime("%Y-%m-%d"),
        iso_utc=dt_utc.isoformat(),
        timezone=tz_name,
        julian_day=round(float(jd_ut), 8),
    )


def make_time_value_from_epoch_ut(epoch_ut: Epoch, tz_name: str) -> TimeValue:
    """Build a TimeValue schema object from an Epoch (UT)."""
    return make_time_value_from_jd_ut(epoch_ut.jde(), tz_name)


def local_day_bounds_jd_ut(target_date: date, tz_name: str) -> tuple[float, float]:
    """Return (jd_start_ut, jd_end_ut) covering 00:00:00 to 24:00:00 local time."""
    tz = get_zoneinfo(tz_name)
    dt_start = datetime.combine(target_date, time(0, 0, 0), tzinfo=tz)
    dt_end = datetime.combine(target_date + timedelta(days=1), time(0, 0, 0), tzinfo=tz)
    return datetime_to_epoch_ut(dt_start).jde(), datetime_to_epoch_ut(dt_end).jde()


def normalize_deg_360(deg: float) -> float:
    """Normalize an angle in degrees to [0, 360)."""
    return deg % 360.0


def normalize_deg_180(deg: float) -> float:
    """Normalize an angle in degrees to (-180, 180]."""
    val = (deg + 180.0) % 360.0 - 180.0
    return 180.0 if val == -180.0 else val


def format_dms(deg: float, include_sign: bool = True, sec_decimals: int = 2) -> str:
    """Format decimal degrees as DD° MM' SS\" (e.g. -6° 12' 31.68\")."""
    sign = "-" if deg < 0 else ("" if not include_sign else "")
    abs_deg = abs(deg)
    d = int(math.floor(abs_deg))
    rem_min = (abs_deg - d) * 60.0
    m = int(math.floor(rem_min))
    s = (rem_min - m) * 60.0
    # Handle rounding carry at 60.00 seconds
    s_rounded = round(s, sec_decimals)
    if s_rounded >= 60.0:
        s_rounded -= 60.0
        m += 1
    if m >= 60:
        m -= 60
        d += 1
    if sec_decimals == 0:
        return f"{sign}{d}° {m:02d}' {int(s_rounded):02d}\""
    return f"{sign}{d}° {m:02d}' {s_rounded:0{3 + sec_decimals}.{sec_decimals}f}\""


def format_minutes_dms(minutes: float) -> str:
    """Format minutes (such as Equation of Time) as +/-MMm SS.SSs."""
    sign = "-" if minutes < 0 else "+"
    abs_min = abs(minutes)
    m = int(math.floor(abs_min))
    s = (abs_min - m) * 60.0
    s_rounded = round(s, 2)
    if s_rounded >= 60.0:
        s_rounded -= 60.0
        m += 1
    return f"{sign}{m:02d}m {s_rounded:05.2f}s"


def format_hms(ra_deg: float) -> str:
    """Format Right Ascension (degrees) as HHh MMm SS.SSs."""
    hours = normalize_deg_360(ra_deg) / 15.0
    h = int(math.floor(hours))
    rem_min = (hours - h) * 60.0
    m = int(math.floor(rem_min))
    s = (rem_min - m) * 60.0
    s_rounded = round(s, 2)
    if s_rounded >= 60.0:
        s_rounded -= 60.0
        m += 1
    if m >= 60:
        m -= 60
        h = (h + 1) % 24
    return f"{h:02d}h {m:02d}m {s_rounded:05.2f}s"


def make_angle_value(deg: float, decimals: int = 6) -> AngleValue:
    """Create an AngleValue model from decimal degrees."""
    rounded = round(float(deg), decimals)
    return AngleValue(decimal=rounded, dms=format_dms(rounded))


def make_ra_value(ra_deg: float) -> RightAscensionValue:
    """Create a RightAscensionValue model from RA in decimal degrees."""
    deg_norm = normalize_deg_360(float(ra_deg))
    return RightAscensionValue(
        degrees=round(deg_norm, 6),
        hours=round(deg_norm / 15.0, 6),
        hms=format_hms(deg_norm),
    )


def dip_of_horizon_deg(elevation_m: float) -> float:
    """Calculate horizon dip in degrees: dip = 1.76' * sqrt(elevation_m)."""
    h = max(0.0, float(elevation_m))
    dip_arcmin = DIP_COEFFICIENT_ARCMIN * math.sqrt(h)
    return dip_arcmin / 60.0


def bennett_refraction_deg(true_alt_deg: float, pressure_mbar: float = 1010.0, temp_c: float = 10.0) -> float:
    """Compute atmospheric refraction in degrees for a true altitude.

    Combines PyMeeus' Meeus/Saemundsson ``Coordinates.refraction_true2apparent``
    for bodies near/above the horizon with the standard Bennett/Meeus formula
    (Meeus Ch. 16, eq. 16.4), scaled by pressure and temperature.
    """
    if true_alt_deg < -2.0:
        return 0.0
    # Use PyMeeus refraction_true2apparent (returns apparent altitude in degrees)
    apparent_alt = float(
        Coordinates.refraction_true2apparent(
            Angle(true_alt_deg), pressure=pressure_mbar, temperature=temp_c
        )()
    )
    refraction = apparent_alt - true_alt_deg
    return max(0.0, refraction)


def equation_of_time_minutes(epoch_tt: Epoch) -> float:
    """Compute Equation of Time in signed minutes using PyMeeus (Meeus Ch. 28).

    Positive means Apparent Sun is ahead of Mean Sun (transit before local mean noon).
    """
    # Sun mean longitude L0 (Meeus eq. 28.2)
    tau = (epoch_tt.jde() - 2451545.0) / 365250.0
    l0 = (
        280.4664567
        + 360007.6982779 * tau
        + 0.03032028 * tau**2
        + (tau**3) / 49931.0
        - (tau**4) / 15300.0
        - (tau**5) / 2000000.0
    ) % 360.0
    lon, lat, _r = Sun.apparent_geocentric_position(epoch_tt)
    eps = Coordinates.true_obliquity(epoch_tt)
    alpha, _dec = Coordinates.ecliptical2equatorial(lon, lat, eps)
    dpsi = Coordinates.nutation_longitude(epoch_tt)
    diff_deg = l0 - 0.0057183 - alpha.to_positive()() + dpsi() * math.cos(math.radians(eps()))
    diff_deg = normalize_deg_180(diff_deg)
    return diff_deg * 4.0


def gast_degrees(epoch_ut: Epoch, epoch_tt: Epoch) -> float:
    """Compute Greenwich Apparent Sidereal Time in degrees [0, 360)."""
    eps = Coordinates.true_obliquity(epoch_tt)
    dpsi = Coordinates.nutation_longitude(epoch_tt)
    # PyMeeus apparent_sidereal_time returns fraction of a day [0, 1)
    gast_frac = float(epoch_ut.apparent_sidereal_time(eps, dpsi))
    return normalize_deg_360(gast_frac * 360.0)


def local_hour_angle_deg(epoch_ut: Epoch, epoch_tt: Epoch, lon_east_deg: float, ra_deg: float) -> float:
    """Compute Local Hour Angle in degrees (-180, 180]. East longitude is positive."""
    gast = gast_degrees(epoch_ut, epoch_tt)
    return normalize_deg_180(gast + lon_east_deg - ra_deg)


def equatorial_to_horizontal_north(
    hour_angle_deg: float, dec_deg: float, lat_deg: float
) -> tuple[float, float]:
    """Convert equatorial (HA, Dec) to horizontal (Azimuth from North CW, Altitude).

    Uses PyMeeus ``Coordinates.equatorial2horizontal`` which measures azimuth
    westward from South; adding 180° converts it to clockwise from North (UTSB).
    """
    az_south_west, alt = Coordinates.equatorial2horizontal(
        Angle(hour_angle_deg), Angle(dec_deg), Angle(lat_deg)
    )
    az_north_cw = normalize_deg_360(float(az_south_west()) + 180.0)
    return az_north_cw, float(alt())


def angular_separation_deg(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Compute angular separation (degrees) using PyMeeus."""
    sep = Coordinates.angular_separation(
        Angle(lon1), Angle(lat1), Angle(lon2), Angle(lat2)
    )
    return float(sep())


def sun_equatorial_geocentric(epoch_tt: Epoch) -> dict[str, float]:
    """Compute high-precision apparent geocentric Sun coordinates via PyMeeus VSOP87."""
    lon, lat, radius_au = Sun.apparent_geocentric_position(epoch_tt)
    eps = Coordinates.true_obliquity(epoch_tt)
    ra, dec = Coordinates.ecliptical2equatorial(lon, lat, eps)
    return {
        "lon": normalize_deg_360(float(lon())),
        "lat": float(lat()),
        "r_au": float(radius_au),
        "ra": normalize_deg_360(float(ra())),
        "dec": float(dec()),
        "eps": float(eps()),
    }


def moon_equatorial_geocentric(epoch_tt: Epoch) -> dict[str, float]:
    """Compute apparent geocentric Moon coordinates via PyMeeus (ELP-2000/82)."""
    ecl_lon, ecl_lat, dist_km, hp_angle = Moon.apparent_ecliptical_pos(epoch_tt)
    eps = Coordinates.true_obliquity(epoch_tt)
    ra, dec = Coordinates.ecliptical2equatorial(ecl_lon, ecl_lat, eps)
    hp_deg = float(hp_angle())
    # Topocentric/geocentric angular semi-diameter (Meeus Ch. 55): sin(s) = 0.272481 * sin(HP)
    sd_rad = math.asin(0.272481 * math.sin(math.radians(hp_deg)))
    sd_deg = math.degrees(sd_rad)
    return {
        "lon": normalize_deg_360(float(ecl_lon())),
        "lat": float(ecl_lat()),
        "dist_km": float(dist_km),
        "dist_au": float(dist_km) / AU_KM,
        "hp": hp_deg,
        "sd": sd_deg,
        "ra": normalize_deg_360(float(ra())),
        "dec": float(dec()),
        "eps": float(eps()),
    }


def indonesian_weekday(d: date) -> str:
    """Return Indonesian weekday name for a date."""
    return INDONESIAN_WEEKDAYS[d.weekday()]


def find_root_brent(func, a: float, b: float, tol: float = 1e-8, max_iter: int = 80) -> Optional[float]:
    """Simple bracketed bisection/secant root finder on [a, b] where func(a)*func(b) <= 0."""
    fa = func(a)
    fb = func(b)
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    if fa * fb > 0.0:
        return None
    lo, hi = a, b
    flo, fhi = fa, fb
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        if abs(hi - lo) < tol:
            return mid
        fmid = func(mid)
        if abs(fmid) < 1e-12:
            return mid
        if flo * fmid <= 0.0:
            hi, fhi = mid, fmid
        else:
            lo, flo = mid, fmid
    return 0.5 * (lo + hi)
