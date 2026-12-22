"""Qibla direction and Rashdul Qibla endpoint."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.core.astro_utils import get_zoneinfo, parse_date
from app.core.config import settings
from app.schemas import QiblaResponse
from app.services.qibla_service import calculate_qibla

router = APIRouter(prefix="/api/v1", tags=["Kiblat"])


@router.get(
    "/qibla",
    response_model=QiblaResponse,
    summary="Arah Kiblat, Jarak Ka'bah & Rashdul Qibla",
    description=(
        "Menghitung azimuth kiblat dari Utara searah jarum jam (UTSB), sudut arah dari Barat ke Utara (B-U), "
        "jarak ke Ka'bah (trigonometri bola & Vincenty WGS84), serta waktu bayang-bayang kiblat (Rashdul Qibla) harian."
    ),
)
def qibla(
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
    date: Optional[str] = Query(
        default=None,
        description="Tanggal perhitungan Rashdul Qibla format YYYY-MM-DD. Default: hari ini di zona waktu `tz`.",
    ),
    tz: str = Query(
        default=settings.default_timezone,
        description="Zona waktu IANA (default: Asia/Jakarta).",
    ),
) -> QiblaResponse:
    try:
        tz_info = get_zoneinfo(tz)
        target_date = parse_date(date) if date else datetime.now(tz_info).date()
        return calculate_qibla(lat, lon, elev, target_date, tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
