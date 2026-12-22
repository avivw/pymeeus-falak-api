"""Islamic prayer times endpoint."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.core.astro_utils import get_zoneinfo, parse_date
from app.core.config import (
    DEFAULT_FAJR_ANGLE,
    DEFAULT_IHTIYATH_MINUTES,
    DEFAULT_ISHA_ANGLE,
    settings,
)
from app.schemas import PrayerTimesResponse
from app.services.prayer_service import calculate_prayer_times

router = APIRouter(prefix="/api/v1", tags=["Waktu Salat"])


@router.get(
    "/prayer-times",
    response_model=PrayerTimesResponse,
    summary="Jadwal Waktu Salat Harian",
    description=(
        "Menghitung jadwal waktu salat lengkap (Imsak, Subuh, Terbit/Syuruq, Dhuha, Dzuhur, Ashar, Maghrib, Isya) "
        "berdasarkan posisi matahari akurat PyMeeus dengan koreksi dip ufuk, refraksi atmosfer, semidiameter, dan ihtiyath."
    ),
)
def prayer_times(
    date: str = Query(..., description="Tanggal jadwal format YYYY-MM-DD (mis. 2026-12-22)."),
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
    fajr_angle: float = Query(
        default=DEFAULT_FAJR_ANGLE,
        gt=0.0,
        le=30.0,
        description="Sudut depresi matahari waktu Subuh dalam derajat (default: 20° Kemenag RI).",
    ),
    isha_angle: float = Query(
        default=DEFAULT_ISHA_ANGLE,
        gt=0.0,
        le=30.0,
        description="Sudut depresi matahari waktu Isya dalam derajat (default: 18° Kemenag RI).",
    ),
    ihtiyath: float = Query(
        default=DEFAULT_IHTIYATH_MINUTES,
        ge=0.0,
        le=15.0,
        description="Waktu kehati-hatian (ihtiyath) dalam menit (default: 2 menit).",
    ),
    asr_method: Literal["shafi", "hanafi"] = Query(
        default="shafi",
        description="Mazhab perhitungan Ashar: `shafi` (rasio bayangan 1) atau `hanafi` (rasio bayangan 2).",
    ),
) -> PrayerTimesResponse:
    try:
        target_date = parse_date(date)
        get_zoneinfo(tz)
        return calculate_prayer_times(
            target_date=target_date,
            lat_deg=lat,
            lon_east_deg=lon,
            elev_m=elev,
            tz_name=tz,
            fajr_angle=fajr_angle,
            isha_angle=isha_angle,
            ihtiyath_minutes=ihtiyath,
            asr_method=asr_method,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
