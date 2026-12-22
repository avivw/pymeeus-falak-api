"""Gregorian <-> Hijri calendar conversion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.core.astro_utils import parse_date
from app.schemas import CalendarConvertResponse, HijriToGregorianResponse
from app.services.hijri_service import convert_gregorian_to_hijri, convert_hijri_to_gregorian

router = APIRouter(prefix="/api/v1/calendar", tags=["Kalender Hijriah"])


@router.get(
    "/convert",
    response_model=CalendarConvertResponse,
    summary="Konversi Masehi ke Hijriah (Arithmetical & Hisab MABIMS)",
    description=(
        "Mengonversi tanggal Masehi (YYYY-MM-DD) ke kalender Hijriah menggunakan dua metode sekaligus: "
        "arithmetical/tabular (`Epoch.gregorian2moslem` PyMeeus) dan berbasis hisab Neo-MABIMS Jakarta."
    ),
)
def convert_calendar(
    date: str = Query(..., description="Tanggal Masehi format YYYY-MM-DD (mis. 2026-12-22)."),
) -> CalendarConvertResponse:
    try:
        target_date = parse_date(date)
        return convert_gregorian_to_hijri(target_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/hijri-to-gregorian",
    response_model=HijriToGregorianResponse,
    summary="Konversi Hijriah ke Masehi (Arithmetical)",
    description="Mengonversi tanggal Hijriah ke tanggal Masehi menggunakan `Epoch.moslem2gregorian` PyMeeus.",
)
def hijri_to_gregorian(
    year: int = Query(..., ge=1, le=2000, description="Tahun Hijriah (mis. 1448)."),
    month: int = Query(..., ge=1, le=12, description="Bulan Hijriah (1–12)."),
    day: int = Query(..., ge=1, le=30, description="Hari dalam bulan Hijriah (1–30)."),
) -> HijriToGregorianResponse:
    try:
        return convert_hijri_to_gregorian(year, month, day)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
