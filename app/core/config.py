"""Application configuration and astronomical/falak constants."""

from __future__ import annotations

import os
from dataclasses import dataclass

# Astronomical & Geodetic constants (WGS84 / Meeus)
EARTH_EQUATORIAL_RADIUS_KM = 6378.137
EARTH_FLATTENING = 1.0 / 298.257223563
EARTH_POLAR_RADIUS_KM = EARTH_EQUATORIAL_RADIUS_KM * (1.0 - EARTH_FLATTENING)
EARTH_MEAN_RADIUS_KM = 6371.0088

# Solar standard apparent altitude at sunrise/sunset (upper limb + mean refraction)
SUN_STANDARD_HORIZON_ALT_DEG = -50.0 / 60.0  # -0° 50' (-0.833333...°)
STANDARD_REFRACTION_ARCMIN = 34.0
SUN_MEAN_SEMIDIAMETER_ARCMIN = 16.0
DIP_COEFFICIENT_ARCMIN = 1.76  # dip = 1.76' * sqrt(elevation_m)

# Ka'bah coordinates (Masjid al-Haram, Makkah)
KAABAH_LAT = 21.4225
KAABAH_LON = 39.8262
KAABAH_ELEV_M = 304.0

# MABIMS Imkanur Rukyat criteria (2021 revision / Neo-MABIMS)
MABIMS_MIN_ALTITUDE_DEG = 3.0
MABIMS_MIN_ELONGATION_DEG = 6.4

# Default prayer time parameters (Kemenag RI standard)
DEFAULT_FAJR_ANGLE = 20.0
DEFAULT_ISHA_ANGLE = 18.0
DEFAULT_DHUHA_ANGLE = 4.5
DEFAULT_IHTIYATH_MINUTES = 2.0
DEFAULT_IMSAK_OFFSET_MINUTES = 10.0

# Solar semi-diameter at 1 AU (arcseconds, Meeus standard)
SUN_SEMIDIAMETER_1AU_ARCSEC = 959.63

# Hijri month names (Indonesian / standard Islamic)
HIJRI_MONTHS = [
    "Muharram",
    "Safar",
    "Rabi'ul Awwal",
    "Rabi'ul Akhir",
    "Jumadil Awwal",
    "Jumadil Akhir",
    "Rajab",
    "Sya'ban",
    "Ramadhan",
    "Syawwal",
    "Dzulqa'dah",
    "Dzulhijjah",
]

# Indonesian weekday names (index 0 = Monday .. 6 = Sunday matching datetime.weekday())
INDONESIAN_WEEKDAYS = [
    "Senin",
    "Selasa",
    "Rabu",
    "Kamis",
    "Jumat",
    "Sabtu",
    "Ahad",
]


def _parse_cors_origins(raw: str) -> list[str]:
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return items if items else ["*"]


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Falak PyMeeus API")
    app_version: str = os.getenv("APP_VERSION", "1.0.0")
    default_timezone: str = os.getenv("DEFAULT_TIMEZONE", "Asia/Jakarta")
    default_latitude: float = float(os.getenv("DEFAULT_LATITUDE", "-6.2088"))
    default_longitude: float = float(os.getenv("DEFAULT_LONGITUDE", "106.8456"))
    default_elevation: float = float(os.getenv("DEFAULT_ELEVATION", "10.0"))
    cors_origins: tuple[str, ...] = tuple(
        _parse_cors_origins(os.getenv("CORS_ORIGINS", "*"))
    )


settings = Settings()
