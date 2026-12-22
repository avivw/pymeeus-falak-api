"""Hilal & Ijtima' calculation endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.core.astro_utils import get_zoneinfo, parse_date
from app.core.config import settings
from app.schemas import HilalCriteriaResponse, IjtimaResponse
from app.services.hilal_service import get_hilal_criteria, get_ijtima_for_month

router = APIRouter(prefix="/api/v1/hilal", tags=["Hilal & Ijtima'"])


@router.get(
    "/ijtima",
    response_model=IjtimaResponse,
    summary="Waktu Ijtima' (Konjungsi Geosentris)",
    description=(
        "Menghitung waktu pasti terjadinya ijtima' (New Moon / konjungsi geosentris Bulan-Matahari) "
        "pada bulan Masehi yang diminta dalam waktu lokal, UTC, Julian Day (UT & TT), dan Delta T."
    ),
)
def ijtima(
    year: int = Query(..., ge=1900, le=2200, description="Tahun Masehi (mis. 2026)."),
    month: int = Query(..., ge=1, le=12, description="Bulan Masehi (1–12)."),
    tz: str = Query(
        default=settings.default_timezone,
        description="Zona waktu IANA (default: Asia/Jakarta).",
    ),
) -> IjtimaResponse:
    try:
        get_zoneinfo(tz)
        return get_ijtima_for_month(year, month, tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/criteria",
    response_model=HilalCriteriaResponse,
    summary="Kriteria Visibilitas Hilal (MABIMS & Wujudul Hilal)",
    description=(
        "Menghitung kondisi hilal tepat saat matahari terbenam (ghurub): waktu ghurub & moonset, "
        "lama hilal di atas ufuk (mukuts), tinggi hilal haqiqi/toposentris/mar'i (koreksi paralaks, "
        "refraksi, semidiameter, dan dip ufuk), elongasi, selisih azimuth, sudut crescens, serta evaluasi "
        "terhadap kriteria Imkanur Rukyat Neo-MABIMS (tinggi mar'i ≥ 3° & elongasi ≥ 6.4°) dan Wujudul Hilal."
    ),
)
def hilal_criteria(
    date: str = Query(..., description="Tanggal pengamatan format YYYY-MM-DD (mis. 2026-12-09)."),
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
) -> HilalCriteriaResponse:
    try:
        target_date = parse_date(date)
        get_zoneinfo(tz)
        return get_hilal_criteria(target_date, lat, lon, elev, tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
