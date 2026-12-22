"""Main FastAPI application entry point for Falak PyMeeus API."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.astro_utils import get_pymeeus_version
from app.core.config import settings
from app.routers import calendar, eclipse, ephemeris, hilal, prayer, qibla
from app.schemas import HealthResponse

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "REST API Ilmu Falak lengkap berbasis algoritma astronomi Jean Meeus melalui library **PyMeeus**. "
        "Mencakup ephemeris Matahari & Bulan, fase bulan, ijtima' & kriteria hilal (Neo-MABIMS & Wujudul Hilal), "
        "jadwal waktu salat, arah kiblat & Rashdul Qibla, prediksi gerhana, serta konversi kalender Masehi ↔ Hijriah."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Sistem"],
    summary="Status Kesehatan API",
    description="Mengembalikan status API, versi aplikasi, dan versi library `pymeeus` yang terpasang.",
)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        pymeeus_version=get_pymeeus_version(),
    )


app.include_router(ephemeris.router)
app.include_router(hilal.router)
app.include_router(prayer.router)
app.include_router(qibla.router)
app.include_router(eclipse.router)
app.include_router(calendar.router)
