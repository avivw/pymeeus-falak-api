"""Pydantic v2 response schemas for Falak PyMeeus API."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class AngleValue(BaseModel):
    """Angle represented in both decimal degrees and DMS format."""

    decimal: float = Field(..., description="Sudut dalam derajat desimal")
    dms: str = Field(..., description="Sudut dalam format DD° MM' SS\"")


class RightAscensionValue(BaseModel):
    """Right Ascension represented in decimal degrees, decimal hours, and HMS format."""

    degrees: float = Field(..., description="RA dalam derajat desimal (0–360)")
    hours: float = Field(..., description="RA dalam jam desimal (0–24)")
    hms: str = Field(..., description="RA dalam format HHh MMm SS.SSs")


class TimeValue(BaseModel):
    """Timestamp represented in local timezone, UTC, and Julian Day."""

    iso_local: str = Field(..., description="Waktu lokal format ISO 8601")
    time_local: str = Field(..., description="Jam lokal format HH:MM:SS")
    date_local: str = Field(..., description="Tanggal lokal format YYYY-MM-DD")
    iso_utc: str = Field(..., description="Waktu UTC format ISO 8601")
    timezone: str = Field(..., description="Nama zona waktu IANA")
    julian_day: float = Field(..., description="Julian Day (UT)")


class LocationInfo(BaseModel):
    """Observer geographic coordinates."""

    latitude: float
    longitude: float
    elevation_m: float
    timezone: str


class HealthResponse(BaseModel):
    status: str = "ok"
    app_name: str
    version: str
    pymeeus_version: str


class SunPositionData(BaseModel):
    right_ascension: RightAscensionValue
    declination: AngleValue
    apparent_longitude: AngleValue
    apparent_latitude: AngleValue
    equation_of_time_minutes: float
    equation_of_time_dms: str
    semi_diameter: AngleValue
    distance_au: float
    azimuth: AngleValue
    altitude_haqiqi: AngleValue = Field(..., description="Tinggi geometris/haqiqi (tanpa refraksi/dip)")
    altitude_mari: AngleValue = Field(..., description="Tinggi tampak/mar'i (dengan koreksi refraksi dan dip ufuk)")
    refraction_arcmin: float
    dip_arcmin: float
    sunrise: Optional[TimeValue] = None
    transit: Optional[TimeValue] = None
    sunset: Optional[TimeValue] = None


class SunPositionResponse(BaseModel):
    timestamp: TimeValue
    location: LocationInfo
    delta_t_seconds: float
    sun: SunPositionData


class MoonPositionData(BaseModel):
    right_ascension: RightAscensionValue
    declination: AngleValue
    ecliptic_longitude: AngleValue
    ecliptic_latitude: AngleValue
    distance_km: float
    horizontal_parallax: AngleValue
    semi_diameter: AngleValue
    illuminated_fraction_percent: float
    azimuth: AngleValue
    altitude_haqiqi: AngleValue = Field(..., description="Tinggi geosentris/haqiqi (tanpa paralaks, refraksi, dip)")
    altitude_topocentric: AngleValue = Field(..., description="Tinggi toposentris (dengan paralaks)")
    altitude_mari: AngleValue = Field(..., description="Tinggi mar'i (dengan paralaks, refraksi, dip)")
    refraction_arcmin: float
    dip_arcmin: float
    elongation_geocentric: AngleValue
    elongation_topocentric: AngleValue
    moon_age_days: float
    phase_name: str


class MoonPositionResponse(BaseModel):
    timestamp: TimeValue
    location: LocationInfo
    delta_t_seconds: float
    moon: MoonPositionData


class MoonPhaseItem(BaseModel):
    phase: str
    phase_id: Literal["new_moon", "first_quarter", "full_moon", "last_quarter"]
    time: TimeValue
    julian_day_tt: float
    delta_t_seconds: float


class MoonPhasesResponse(BaseModel):
    year: int
    month: int
    timezone: str
    phases: list[MoonPhaseItem]


class IjtimaResponse(BaseModel):
    year: int
    month: int
    timezone: str
    ijtima: TimeValue
    julian_day_tt: float
    delta_t_seconds: float
    sun_ecliptic_longitude: AngleValue
    moon_ecliptic_longitude: AngleValue
    hijri_month_candidate: str


class HilalEvaluation(BaseModel):
    wujudul_hilal: bool
    wujudul_hilal_reason: str
    mabims_eligible: bool
    mabims_min_altitude_deg: float
    mabims_min_elongation_deg: float
    mabims_reason: str
    conclusion: str


class HilalCriteriaResponse(BaseModel):
    date: str
    location: LocationInfo
    ghurub_sunset: Optional[TimeValue]
    moonset: Optional[TimeValue]
    ijtima_nearest: TimeValue
    moon_age_at_sunset_hours: float
    mukuts_minutes: Optional[float]
    mukuts_formatted: Optional[str]
    sun_azimuth: AngleValue
    sun_altitude_haqiqi: AngleValue
    moon_azimuth: AngleValue
    azimuth_difference: AngleValue = Field(..., description="Selisih azimuth bulan - matahari (ΔA)")
    crescent_angle_deg: float = Field(..., description="Sudut crescens / orientasi sabit terhadap cakrawala")
    moon_altitude_haqiqi: AngleValue = Field(..., description="Tinggi hilal geosentris/haqiqi (pusat bulan)")
    moon_altitude_topocentric_center: AngleValue = Field(..., description="Tinggi hilal toposentris pusat bulan (setelah paralaks)")
    moon_altitude_mari: AngleValue = Field(..., description="Tinggi hilal mar'i (dengan koreksi paralaks, refraksi, semidiameter, dip)")
    elongation_geocentric: AngleValue
    elongation_topocentric: AngleValue
    moon_horizontal_parallax: AngleValue
    moon_semi_diameter: AngleValue
    refraction_arcmin: float
    dip_arcmin: float
    illuminated_fraction_percent: float
    evaluation: HilalEvaluation


class PrayerTimeEntry(BaseModel):
    name: str
    time: Optional[TimeValue]
    note: Optional[str] = None


class PrayerTimesParameters(BaseModel):
    fajr_angle: float
    isha_angle: float
    dhuha_angle: float
    ihtiyath_minutes: float
    asr_method: Literal["shafi", "hanafi"]
    dip_arcmin: float


class PrayerTimesResponse(BaseModel):
    date: str
    location: LocationInfo
    parameters: PrayerTimesParameters
    equation_of_time_minutes: float
    sun_declination: AngleValue
    times: dict[str, Optional[TimeValue]]
    schedule: list[PrayerTimeEntry]


class RashdulQiblaEvent(BaseModel):
    type: str
    description: str
    time: TimeValue
    sun_azimuth: AngleValue
    sun_altitude: AngleValue
    shadow_direction: AngleValue


class QiblaResponse(BaseModel):
    location: LocationInfo
    kaabah: dict[str, float]
    date: str
    azimuth_from_north_utsb: AngleValue = Field(..., description="Azimuth kiblat dari Utara searah jarum jam (UTSB)")
    direction_from_west_to_north: AngleValue = Field(..., description="Sudut arah kiblat dari Barat ke Utara (B-U) / Selatan sesuai posisi")
    compass_description: str
    distance_km_spherical: float
    distance_km_vincenty: float
    is_annual_istiqbal_kiblat: bool
    rashdul_qibla_events: list[RashdulQiblaEvent]


class EclipseItem(BaseModel):
    category: Literal["solar", "lunar"]
    eclipse_type: str
    peak_time: TimeValue
    julian_day_tt: float
    delta_t_seconds: float
    magnitude: Optional[float] = None
    gamma: Optional[float] = None


class EclipseResponse(BaseModel):
    year: int
    timezone: str
    count: int
    eclipses: list[EclipseItem]


class HijriDateInfo(BaseModel):
    year: int
    month: int
    month_name: str
    day: int
    formatted: str
    weekday: str


class CalendarConvertResponse(BaseModel):
    gregorian_date: str
    weekday: str
    julian_day_ut: float
    arithmetical_hijri: HijriDateInfo
    hisab_mabims_hijri: HijriDateInfo
    note: str


class HijriToGregorianResponse(BaseModel):
    hijri: HijriDateInfo
    gregorian_date: str
    weekday: str
    julian_day_ut: float
    method: str
