"""Solar and Lunar eclipses endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.core.astro_utils import get_zoneinfo
from app.core.config import settings
from app.schemas import EclipseResponse
from app.services.eclipse_service import get_eclipses_for_year

router = APIRouter(prefix="/api/v1/eclipses", tags=["Gerhana"])


@router.get(
    "/next",
    response_model=EclipseResponse,
    summary="Daftar Gerhana Matahari & Bulan Tahunan",
    description=(
        "Menampilkan seluruh gerhana matahari (Total, Cincin, Hibrida, Sebagian) dan gerhana bulan "
        "(Total, Sebagian, Penumbra) dalam tahun Masehi yang diminta berdasarkan algoritma Jean Meeus Bab 54 dan PyMeeus."
    ),
)
def next_eclipses(
    year: int = Query(..., ge=1900, le=2200, description="Tahun Masehi (mis. 2026)."),
    tz: str = Query(
        default=settings.default_timezone,
        description="Zona waktu IANA (default: Asia/Jakarta).",
    ),
) -> EclipseResponse:
    try:
        get_zoneinfo(tz)
        return get_eclipses_for_year(year, tz)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
