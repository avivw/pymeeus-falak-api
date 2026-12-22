# Falak PyMeeus API

REST API Ilmu Falak lengkap menggunakan **Python**, **FastAPI**, **Pydantic v2**, dan algoritma astronomi Jean Meeus melalui library **PyMeeus** (tanpa library astronomi lain).

## Fitur Utama

- **Ephemeris Matahari**: RA, deklinasi ($\delta$), *Equation of Time* (EoT), *semi-diameter* (SD), jarak bumi-matahari (AU), azimuth (UTSB), altitude haqiqi & mar'i (refraksi + dip ufuk), serta waktu sunrise, transit, dan sunset (*ghurub*).
- **Ephemeris Bulan**: RA, deklinasi, bujur/lintang ekliptika, *horizontal parallax* (HP), *semi-diameter* (SD), *illuminated fraction* (%), azimuth, altitude haqiqi/toposentris/mar'i, elongasi geosentris & toposentris, umur bulan, serta jadwal fase bulanan (`Moon.moon_phase()`).
- **Hisab Awal Bulan & Hilal**: Waktu ijtima' (konjungsi geosentris) dengan koreksi $\Delta T$ (TT $\leftrightarrow$ UT), kondisi hilal tepat saat *ghurub* (*moonset*, *mukuts*, tinggi haqiqi/toposentris/mar'i dengan paralaks + refraksi + SD + dip ufuk, elongasi, selisih azimuth, sudut *crescens*), serta evaluasi **Wujudul Hilal** dan **Neo-MABIMS** (tinggi mar'i $\ge 3^\circ$ dan elongasi $\ge 6.4^\circ$).
- **Jadwal Waktu Salat**: Imsak, Subuh, Terbit (Syuruq), Dhuha, Dzuhur, Ashar (`shafi` & `hanafi`), Maghrib, dan Isya dengan opsi `fajr_angle`, `isha_angle`, dan `ihtiyath`.
- **Arah Kiblat & Rashdul Qibla**: Azimuth UTSB, sudut dari Barat ke Utara (B-U), jarak ke Ka'bah (trigonometri bola & Vincenty WGS84), dan waktu bayang-bayang kiblat harian serta deteksi Istiqbal Kiblat tahunan.
- **Gerhana Matahari & Bulan**: Daftar gerhana tahunan menggunakan algoritma Jean Meeus Bab 54 dan PyMeeus (lengkap dengan jenis, magnitude, gamma, dan waktu puncak).
- **Kalender Hijriah**: Konversi Masehi $\leftrightarrow$ Hijriah menggunakan metode *arithmetical/tabular* (`Epoch.gregorian2moslem` / `moslem2gregorian`) dan estimasi *hisab* Neo-MABIMS Jakarta.

## Struktur Direktori

```text
pymeeus-falak-api/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── schemas.py
│   ├── core/
│   │   ├── config.py
│   │   └── astro_utils.py
│   ├── services/
│   │   ├── sun_service.py
│   │   ├── moon_service.py
│   │   ├── hilal_service.py
│   │   ├── prayer_service.py
│   │   ├── qibla_service.py
│   │   ├── eclipse_service.py
│   │   └── hijri_service.py
│   └── routers/
│       ├── ephemeris.py
│       ├── hilal.py
│       ├── prayer.py
│       ├── qibla.py
│       ├── eclipse.py
│       └── calendar.py
├── tests/
│   └── test_api.py
├── requirements.txt
├── .env.example
└── README.md
```

## Instalasi & Menjalankan Server

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# Linux / macOS
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Dokumentasi interaktif Swagger UI tersedia di `http://127.0.0.1:8000/docs` (ReDoc di `/redoc`).

## Menjalankan Pengujian

```bash
pytest -v
```

## Contoh Perintah `curl`

### 1. Healthcheck
```bash
curl "http://127.0.0.1:8000/health"
```

### 2. Posisi Matahari
```bash
curl "http://127.0.0.1:8000/api/v1/sun/position?datetime=2026-12-22T12:00:00&lat=-6.2088&lon=106.8456&elev=10&tz=Asia/Jakarta"
```

### 3. Posisi & Fase Bulan
```bash
curl "http://127.0.0.1:8000/api/v1/moon/position?datetime=2026-12-22T19:00:00&lat=-6.2088&lon=106.8456&tz=Asia/Jakarta"
curl "http://127.0.0.1:8000/api/v1/moon/phases?year=2026&month=12&tz=Asia/Jakarta"
```

### 4. Ijtima' & Kriteria Hilal
```bash
curl "http://127.0.0.1:8000/api/v1/hilal/ijtima?year=2026&month=12&tz=Asia/Jakarta"
curl "http://127.0.0.1:8000/api/v1/hilal/criteria?date=2026-12-10&lat=-6.2088&lon=106.8456&elev=10&tz=Asia/Jakarta"
```

### 5. Jadwal Waktu Salat
```bash
curl "http://127.0.0.1:8000/api/v1/prayer-times?date=2026-12-22&lat=-6.2088&lon=106.8456&elev=10&tz=Asia/Jakarta&fajr_angle=20&isha_angle=18&ihtiyath=2&asr_method=shafi"
```

### 6. Arah Kiblat & Rashdul Qibla
```bash
curl "http://127.0.0.1:8000/api/v1/qibla?lat=-6.2088&lon=106.8456&date=2026-05-27&tz=Asia/Jakarta"
```

### 7. Gerhana Tahunan
```bash
curl "http://127.0.0.1:8000/api/v1/eclipses/next?year=2026&tz=Asia/Jakarta"
```

### 8. Konversi Kalender Masehi ↔ Hijriah
```bash
curl "http://127.0.0.1:8000/api/v1/calendar/convert?date=2026-12-22"
curl "http://127.0.0.1:8000/api/v1/calendar/hijri-to-gregorian?year=1448&month=7&day=12"
```

## Catatan Teknis

- **Skala Waktu ($\Delta T$)**: Fungsi internal PyMeeus seperti `Moon.moon_phase()` dan posisi planet/matahari/bulan dihitung dalam *Dynamical Time* (TT/TD). Helper di `app/core/astro_utils.py` secara otomatis mengonversi UT $\leftrightarrow$ TT menggunakan `Epoch.tt2ut()`.
- **Koreksi Ufuk & Refraksi**: Menggunakan rumus *dip* ufuk ($\text{dip} = 1.76' \times \sqrt{\text{elevasi}}$) serta fungsi refraksi atmosfer `Coordinates.refraction_true2apparent()` dari PyMeeus.
- **Konvensi Koordinat**: Seluruh parameter input API menggunakan konvensi GPS standar (Lintang Utara positif, Bujur Timur positif). Konversi internal ke konvensi Meeus (seperti azimuth dari Selatan ke Barat pada `equatorial2horizontal`) ditangani otomatis di lapisan `astro_utils.py`.
