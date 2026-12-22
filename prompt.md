```markdown
Buatkan proyek REST API Ilmu Falak lengkap menggunakan **Python**, **FastAPI**, dan library astronomi **PyMeeus** (`https://github.com/architest/pymeeus`).

### 1. Spesifikasi Teknis & Arsitektur Proyek
- **Framework**: FastAPI + Uvicorn + Pydantic v2.
- **Core Library**: `pymeeus` (gunakan modul `Epoch`, `Sun`, `Moon`, `Angle`, `Coordinates`, `Earth`, dan modul terkait dari `pymeeus` secara akurat berdasarkan algoritma Jean Meeus).
- **Timezone & Lokasi Default**: `Asia/Jakarta` (WIB), koordinat default Jakarta (`-6.2088`, `106.8456`, elevasi `10` m) namun semua endpoint berbasis lokasi harus menerima parameter query `lat`, `lon`, `elev` (opsional), dan `tz` (default `Asia/Jakarta`).
- **Struktur Direktori**:
  ```text
  falak-pymeeus-api/
  ├── app/
  │   ├── __init__.py
  │   ├── main.py              # Inisialisasi FastAPI, CORS, healthcheck, routing
  │   ├── schemas.py           # Pydantic models untuk response JSON yang rapi
  │   ├── core/
  │   │   ├── __init__.py
  │   │   ├── config.py        # Konfigurasi default & konstanta falak
  │   │   └── astro_utils.py   # Helper konversi Epoch/Julian Day, derajat/DMS, refraksi, & timezone
  │   ├── services/
  │   │   ├── __init__.py
  │   │   ├── sun_service.py       # Posisi matahari, deklinasi, EoT, terbit/terbenam (ghurub)
  │   │   ├── moon_service.py      # Posisi bulan, fase, ijtima' (new moon), iluminasi, elongasi
  │   │   ├── hilal_service.py     # Hisab awal bulan Hijriah (tinggi hilal haqiqi & mar'i, elongasi, lama hilal/mukuts, kriteria MABIMS)
  │   │   ├── prayer_service.py    # Jadwal waktu salat (Imsak, Subuh, Terbit, Dhuha, Dzuhur, Ashar, Maghrib, Isya)
  │   │   ├── qibla_service.py     # Arah kiblat (azimuth dari Utara & sudut dari Barat), jarak ke Ka'bah, dan bayang-bayang kiblat (rashdul qibla harian)
  │   │   ├── eclipse_service.py   # Pencarian gerhana matahari & bulan terdekat
  │   │   └── hijri_service.py     # Konversi Masehi <-> Hijriah (arithmetical & berbasis hisab)
  │   └── routers/
  │       ├── __init__.py
  │       ├── ephemeris.py     # Endpoint /api/v1/sun & /api/v1/moon
  │       ├── hilal.py         # Endpoint /api/v1/hilal
  │       ├── prayer.py        # Endpoint /api/v1/prayer-times
  │       ├── qibla.py         # Endpoint /api/v1/qibla
  │       ├── eclipse.py       # Endpoint /api/v1/eclipses
  │       └── calendar.py      # Endpoint /api/v1/calendar
  ├── requirements.txt
  ├── .env.example
  └── README.md

```

### 2. Daftar Endpoint Wajib & Detail Output

Semua endpoint harus mengembalikan JSON dengan format waktu lokal (ISO 8601 + string `HH:MM:SS`) sekaligus UTC/Julian Day (JD) jika relevan, serta nilai sudut dalam derajat desimal dan format DMS (`DD° MM' SS"`).

1. **Kesehatan Sistem**:
* `GET /health` -> Status API & versi `pymeeus`.


2. **Ephemeris Matahari & Bulan**:
* `GET /api/v1/sun/position?datetime=...&lat=...&lon=...&tz=...`
* Menghitung: *Right Ascension* (RA), *Declination* (δ), *Equation of Time* (EoT dalam menit & DMS), *Semi-diameter* (SD), jarak bumi-matahari (AU), *Azimuth*, *Altitude* (haqiqi & mar'i), serta waktu *sunrise* dan *sunset* (ghurub).


* `GET /api/v1/moon/position?datetime=...&lat=...&lon=...&tz=...`
* Menghitung: RA, *Declination*, *Ecliptic Longitude/Latitude*, *Horizontal Parallax* (HP), *Semi-diameter* (SD), *Illuminated Fraction* (%), *Azimuth*, *Altitude*, dan *Moon-Sun Elongation*.


* `GET /api/v1/moon/phases?year=2026&month=12&tz=Asia/Jakarta`
* Menggunakan `Moon.moon_phase()` untuk mengembalikan jadwal *New Moon* (Ijtima'), *First Quarter*, *Full Moon*, dan *Last Quarter*.




3. **Hisab Awal Bulan & Hilal**:
* `GET /api/v1/hilal/ijtima?year=2026&month=12&tz=Asia/Jakarta`
* Waktu pasti terjadinya ijtima' (konjungsi geosentris) dalam UTC, waktu lokal, dan Julian Day.


* `GET /api/v1/hilal/criteria?date=YYYY-MM-DD&lat=...&lon=...&elev=10&tz=Asia/Jakarta`
* Menghitung kondisi hilal tepat saat matahari terbenam (ghurub) pada tanggal tersebut:
* Waktu *ghurub* (sunset) & *moonset*.
* *Lama hilal di atas ufuk* (mukuts) dalam menit/detik.
* *Altitude* (tinggi hilal) geosentris/haqiqi dan toposentris/mar'i (dengan koreksi paralaks, refraksi, semidiameter, dan dip ufuk).
* *Elongasi* (jarak busur bulan-matahari).
* *Azimuth* matahari, bulan, dan selisih azimuth (dan sudut *crescens*).
* Evaluasi otomatis terhadap **Kriteria Imkanur Rukyat MABIMS** (Tinggi mar'i ≥ 3° dan Elongasi ≥ 6.4°) serta status **Wujudul Hilal**.






4. **Jadwal Waktu Salat**:
* `GET /api/v1/prayer-times?date=YYYY-MM-DD&lat=...&lon=...&elev=10&tz=Asia/Jakarta&fajr_angle=20&isha_angle=18&ihtiyath=2&asr_method=shafi`
* Menghitung Imsak (-10 menit dari Subuh), Subuh, Terbit (Syuruq), Dhuha (ketinggian matahari 4.5°), Dzuhur (transit + ihtiyath), Ashar (rasio bayangan 1 untuk `shafi`, 2 untuk `hanafi`), Maghrib (sunset + dip + ihtiyath), dan Isya.
* Sertakan opsi `ihtiyath` (dalam menit, default 2 menit).




5. **Arah Kiblat & Rashdul Qibla**:
* `GET /api/v1/qibla?lat=...&lon=...&date=YYYY-MM-DD&tz=Asia/Jakarta`
* Koordinat Ka'bah: `lat = 21.4225`, `lon = 39.8262`.
* Output: Azimuth kiblat dari Utara searah jarum jam (UTSB), arah dari Barat ke Utara (B-U), jarak ke Ka'bah (km) dengan rumus *spherical trigonometry* / *Vincenty*, serta waktu *Rashdul Qibla* (bayang-bayang kiblat) harian jika terjadi pada tanggal tersebut.




6. **Gerhana (Eclipses)**:
* `GET /api/v1/eclipses/next?year=2026&tz=Asia/Jakarta`
* Menampilkan daftar gerhana matahari dan bulan terdekat dalam tahun yang diminta beserta jenis dan waktu puncaknya.




7. **Kalender Hijriah**:
* `GET /api/v1/calendar/convert?date=YYYY-MM-DD` (konversi Masehi ke Hijriah).



### 3. Ketentuan Implementasi Penting

1. **Akurasi Algoritma PyMeeus**:
* Jangan gunakan library astronomi lain (seperti `skyfield`, `ephem`, atau `astropy`). Seluruh perhitungan inti benda langit harus murni menggunakan `pymeeus`.
* Perhatikan bahwa `pymeeus` menggunakan **Dynamical Time (TD/TT)** untuk beberapa fungsi internal; pastikan konversi ke **UT/UTC** (menggunakan `Delta T`) ditangani dengan benar di `astro_utils.py`.
* Berikan koreksi *dip* ufuk ($\text{dip} = 1.76' \times \sqrt{\text{elevasi}}$) dan refraksi atmosfer standar (Bennett/Meeus) untuk perhitungan *apparent altitude*.


2. **Error Handling & Dokumentasi**:
* Validasi rentang koordinat (`-90 <= lat <= 90`, `-180 <= lon <= 180`) dan format tanggal/waktu.
* Berikan deskripsi/docstring pada setiap endpoint agar dokumentasi Swagger UI (`/docs`) rapi dan informatif.
* Pastikan aplikasi dapat langsung dijalankan dengan perintah `uvicorn app.main:app --reload` tanpa error dependensi.



Silakan buat seluruh struktur folder, file kode Python yang lengkap (tanpa placeholder/TODO), `requirements.txt`, dan `README.md` berisi cara instalasi serta contoh perintah `curl`.
Validasi versi `pymeeus`:** Setelah agent selesai membuat file, pastikan agent benar-benar menjalankan test cepat (`pytest` atau script uji coba lokal) karena beberapa metode di `pymeeus` mengembalikan objek `Epoch` atau tuple sudut dalam radian/derajat.
```