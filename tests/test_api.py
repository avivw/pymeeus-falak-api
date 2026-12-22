"""Automated API & astronomical accuracy tests for Falak PyMeeus API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.astro_utils import equation_of_time_minutes
from app.main import app
from pymeeus.Epoch import Epoch

client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["pymeeus_version"].startswith("0.5.")


def test_sun_position_jakarta():
    res = client.get(
        "/api/v1/sun/position",
        params={
            "datetime": "2026-12-22T12:00:00",
            "lat": -6.2088,
            "lon": 106.8456,
            "elev": 10,
            "tz": "Asia/Jakarta",
        },
    )
    assert res.status_code == 200
    sun = res.json()["sun"]
    # Near winter solstice: declination ≈ -23.44°
    assert -23.6 < sun["declination"]["decimal"] < -23.3
    # Distance around late December (near perihelion): ~0.9837 AU
    assert 0.982 < sun["distance_au"] < 0.986
    # High sun near noon in Jakarta
    assert sun["altitude_haqiqi"]["decimal"] > 65.0
    assert sun["sunrise"] is not None
    assert sun["sunset"] is not None
    assert sun["sunrise"]["time_local"] < sun["transit"]["time_local"] < sun["sunset"]["time_local"]


def test_negative_eot_sign():
    # Around Feb 11, Equation of Time is strongly negative (~-14.2 min)
    eot_feb = equation_of_time_minutes(Epoch(2026, 2, 11.5))
    assert -14.6 < eot_feb < -13.8
    # Around Nov 3, Equation of Time is strongly positive (~+16.4 min)
    eot_nov = equation_of_time_minutes(Epoch(2026, 11, 3.5))
    assert 16.0 < eot_nov < 16.8


def test_moon_position():
    res = client.get(
        "/api/v1/moon/position",
        params={
            "datetime": "2026-12-22T19:00:00",
            "lat": -6.2088,
            "lon": 106.8456,
            "tz": "Asia/Jakarta",
        },
    )
    assert res.status_code == 200
    moon = res.json()["moon"]
    assert 350_000 < moon["distance_km"] < 410_000
    assert 0.0 <= moon["illuminated_fraction_percent"] <= 100.0
    assert 0.0 <= moon["elongation_geocentric"]["decimal"] <= 180.0
    assert 0.8 <= moon["horizontal_parallax"]["decimal"] <= 1.1


def test_moon_phases_dec_2026():
    res = client.get(
        "/api/v1/moon/phases",
        params={"year": 2026, "month": 12, "tz": "Asia/Jakarta"},
    )
    assert res.status_code == 200
    data = res.json()
    phase_ids = [p["phase_id"] for p in data["phases"]]
    assert "new_moon" in phase_ids
    assert "full_moon" in phase_ids
    assert len(data["phases"]) >= 4
    # All returned local dates belong to December 2026
    for p in data["phases"]:
        assert p["time"]["date_local"].startswith("2026-12-")


def test_hilal_ijtima_dec_2026():
    res = client.get(
        "/api/v1/hilal/ijtima",
        params={"year": 2026, "month": 12, "tz": "Asia/Jakarta"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["ijtima"]["date_local"].startswith("2026-12-09")
    # At ijtima', Sun & Moon ecliptic longitudes should agree within ~0.1°
    diff = abs(data["sun_ecliptic_longitude"]["decimal"] - data["moon_ecliptic_longitude"]["decimal"])
    diff = min(diff, 360.0 - diff)
    assert diff < 0.1


def test_hilal_criteria_around_dec_2026_new_moon():
    # On 2026-12-09 (around ijtima') vs 2026-12-10 (day after ijtima')
    res_day1 = client.get(
        "/api/v1/hilal/criteria",
        params={"date": "2026-12-09", "lat": -6.2088, "lon": 106.8456, "elev": 10, "tz": "Asia/Jakarta"},
    )
    res_day2 = client.get(
        "/api/v1/hilal/criteria",
        params={"date": "2026-12-10", "lat": -6.2088, "lon": 106.8456, "elev": 10, "tz": "Asia/Jakarta"},
    )
    assert res_day1.status_code == 200
    assert res_day2.status_code == 200
    d1 = res_day1.json()
    d2 = res_day2.json()
    assert d2["moon_altitude_mari"]["decimal"] > d1["moon_altitude_mari"]["decimal"]
    assert d2["elongation_geocentric"]["decimal"] > d1["elongation_geocentric"]["decimal"]
    assert d2["evaluation"]["mabims_eligible"] is True
    assert d2["mukuts_minutes"] is not None and d2["mukuts_minutes"] > 0


def test_prayer_times_jakarta():
    res_shafi = client.get(
        "/api/v1/prayer-times",
        params={
            "date": "2026-12-22",
            "lat": -6.2088,
            "lon": 106.8456,
            "elev": 10,
            "tz": "Asia/Jakarta",
            "fajr_angle": 20,
            "isha_angle": 18,
            "ihtiyath": 2,
            "asr_method": "shafi",
        },
    )
    res_hanafi = client.get(
        "/api/v1/prayer-times",
        params={
            "date": "2026-12-22",
            "lat": -6.2088,
            "lon": 106.8456,
            "elev": 10,
            "tz": "Asia/Jakarta",
            "asr_method": "hanafi",
        },
    )
    assert res_shafi.status_code == 200
    assert res_hanafi.status_code == 200
    t = res_shafi.json()["times"]
    ordered = ["imsak", "subuh", "terbit", "dhuha", "dzuhur", "ashar", "maghrib", "isya"]
    jds = [t[k]["julian_day"] for k in ordered]
    assert jds == sorted(jds)
    # Hanafi Asr is later than Shafi'i Asr
    assert res_hanafi.json()["times"]["ashar"]["julian_day"] > t["ashar"]["julian_day"]


def test_qibla_jakarta_and_rashdul_qibla():
    res = client.get(
        "/api/v1/qibla",
        params={"lat": -6.2088, "lon": 106.8456, "date": "2026-05-27", "tz": "Asia/Jakarta"},
    )
    assert res.status_code == 200
    data = res.json()
    # Jakarta Qibla azimuth is ~295.15° UTSB (~25.15° B-U)
    assert 295.0 < data["azimuth_from_north_utsb"]["decimal"] < 295.3
    assert 25.0 < data["direction_from_west_to_north"]["decimal"] < 25.3
    # Distance Jakarta -> Ka'bah ~7915–7925 km
    assert 7910.0 < data["distance_km_spherical"] < 7930.0
    assert 7910.0 < data["distance_km_vincenty"] < 7930.0
    # May 27 is right around Rashdul Qibla Akbar (Sun declination ≈ Ka'bah latitude)
    assert data["is_annual_istiqbal_kiblat"] is True
    assert len(data["rashdul_qibla_events"]) >= 1


def test_eclipses_2026():
    res = client.get("/api/v1/eclipses/next", params={"year": 2026, "tz": "Asia/Jakarta"})
    assert res.status_code == 200
    data = res.json()
    # Known 2026 eclipses: Feb 17 Annular Solar, Mar 3 Total Lunar, Aug 12 Total Solar, Aug 28 Partial Lunar
    assert data["count"] == 4
    dates_utc = [e["peak_time"]["iso_utc"][:10] for e in data["eclipses"]]
    assert "2026-02-17" in dates_utc
    assert "2026-03-03" in dates_utc
    assert "2026-08-12" in dates_utc
    assert "2026-08-28" in dates_utc
    by_date = {e["peak_time"]["iso_utc"][:10]: e for e in data["eclipses"]}
    assert "Annular" in by_date["2026-02-17"]["eclipse_type"]
    assert "Total Lunar" in by_date["2026-03-03"]["eclipse_type"]
    assert "Total Solar" in by_date["2026-08-12"]["eclipse_type"]
    assert "Partial Lunar" in by_date["2026-08-28"]["eclipse_type"]


def test_calendar_convert_roundtrip():
    res = client.get("/api/v1/calendar/convert", params={"date": "2026-12-22"})
    assert res.status_code == 200
    data = res.json()
    arith = data["arithmetical_hijri"]
    assert arith["year"] == 1448
    res_back = client.get(
        "/api/v1/calendar/hijri-to-gregorian",
        params={"year": arith["year"], "month": arith["month"], "day": arith["day"]},
    )
    assert res_back.status_code == 200
    assert res_back.json()["gregorian_date"] == "2026-12-22"


def test_validation_errors():
    # Out-of-range latitude -> 422
    assert client.get("/api/v1/sun/position", params={"lat": 95}).status_code == 422
    # Out-of-range longitude -> 422
    assert client.get("/api/v1/qibla", params={"lon": 200}).status_code == 422
    # Bad date format -> 400
    assert client.get("/api/v1/prayer-times", params={"date": "22-12-2026"}).status_code == 400
    # Invalid timezone -> 400
    assert client.get("/api/v1/moon/phases", params={"year": 2026, "month": 12, "tz": "Mars/Olympus"}).status_code == 400
