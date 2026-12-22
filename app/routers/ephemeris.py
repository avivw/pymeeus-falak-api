"""Ephemeris endpoints for Sun and Moon positions and lunar phases."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.core.astro_utils import get_zoneinfo, parse_local_datetime
from app.core.config import settings
from app.schemas import MoonPhasesResponse, MoonPositionResponse, SunPositionResponse
from app.services.moon_service import get_moon_phases_for_month, get_moon_position
from app.services.sun_service import get_sun_position

router = APIRouter(tags=["Ephemeris"])


def _resolve_datetime(dt_param: Optional[str], tz_name: str) -> datetime:
    tz = get_zoneinfo(tz_name)
    if dt_param is None:
        return datetime.now(tz)
    return parse_local_datetime(dt_param, tz_name)


@router.get(
    "/api/v1/sun/position",
    response_model=SunPositionResponse,
    summary="Posisi & Ephemeris Matahari",
    description=(
        "Menghitung posisi geosentris dan toposentris matahari menggunakan algoritma VSOP87 PyMeeus: "
        "Right Ascension (RA), Declination (δ), Equation of Time (EoT), Semi-diameter (SD), "
        "jarak bumi-matahari (AU), Azimuth (UTSB), Altitude (haqiqi & mar'i), serta jadwal sunrise, transit, dan sunset (ghurub)."
    ),
)
def sun_position(
    datetime_str: Optional[str] = Query(
        default=None,
        alias="datetime",
        description="Waktu ISO 8601 (mis. `2026-12-22T18:00:00` atau `2026-12-22T18:00:00+07:00`). Default: waktu saat ini.",
    ),
    lat: float = Query(
        default=settings.default_latitude,
        ge=-90.0,
        le=90.0,
        description="Lintang pengamat dalam derajat desimal (-90 s.d. 90).",
    ),
    lon: float = Query(
        default=settings.default_longitude,
        ge=-180.0,
        le=180.0,
        description="Bujur pengamat dalam derajat desimal (-180 s.d. 180, Timur positif).",
    ),
    elev: float = Query(
        default=settings.default_elevation,
        ge=0.0,
        le=9000.0,
        description="Elevasi pengamat di atas permukaan laut (meter).",
    ),
    tz: str = Query(
        default=settings.default_timezone,
        description="Zona waktu IANA (default: Asia/Jakarta).",
    ),
) -> SunPositionResponse:
    try:
        dt_local = _resolve_datetime(datetime_str, tz)
        return get_sun_position(dt_local, lat, lon, elev, tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/api/v1/moon/position",
    response_model=MoonPositionResponse,
    summary="Posisi & Ephemeris Bulan",
    description=(
        "Menghitung posisi bulan menggunakan PyMeeus (ELP-2000/82): "
        "RA, Declination, Ecliptic Longitude/Latitude, Horizontal Parallax (HP), Semi-diameter (SD), "
        "Illuminated Fraction (%), Azimuth, Altitude (haqiqi, toposentris, mar'i), serta elongasi Bulan-Matahari."
    ),
)
def moon_position(
    datetime_str: Optional[str] = Query(
        default=None,
        alias="datetime",
        description="Waktu ISO 8601 (mis. `2026-12-22T18:00:00`). Default: waktu saat ini.",
    ),
    lat: float = Query(
        default=settings.default_latitude,
        ge=-90.0,
        le=90.0,
        description="Lintang pengamat dalam derajat desimal (-90 s.d. 90).",
    ),
    lon: float = Query(
        default=settings.default_longitude,
        ge=-180.0,
        le=180.0,
        description="Bujur pengamat dalam derajat desimal (-180 s.d. 180, Timur positif).",
    ),
    elev: float = Query(
        default=settings.default_elevation,
        ge=0.0,
        le=9000.0,
        description="Elevasi pengamat di atas permukaan laut (meter).",
    ),
    tz: str = Query(
        default=settings.default_timezone,
        description="Zona waktu IANA (default: Asia/Jakarta).",
    ),
) -> MoonPositionResponse:
    try:
        dt_local = _resolve_datetime(datetime_str, tz)
        return get_moon_position(dt_local, lat, lon, elev, tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/api/v1/moon/phases",
    response_model=MoonPhasesResponse,
    summary="Jadwal Fase Bulan Bulanan",
    description=(
        "Mengembalikan jadwal New Moon (Ijtima'), First Quarter, Full Moon (Purnama), dan Last Quarter "
        "dalam bulan tertentu menggunakan `Moon.moon_phase()` PyMeeus (dengan koreksi Delta T dari TT ke UT)."
    ),
)
def moon_phases(
    year: int = Query(..., ge=1900, le=2200, description="Tahun Masehi (mis. 2026)."),
    month: int = Query(..., ge=1, le=12, description="Bulan Masehi (1–12)."),
    tz: str = Query(
        default=settings.default_timezone,
        description="Zona waktu IANA (default: Asia/Jakarta).",
    ),
) -> MoonPhasesResponse:
    try:
        get_zoneinfo(tz)
        return get_moon_phases_for_month(year, month, tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
