"""Gregorian <-> Hijri calendar conversion (arithmetical & hisab MABIMS via PyMeeus)."""

from __future__ import annotations

from datetime import date, timedelta

from pymeeus.Epoch import Epoch
from pymeeus.Moon import Moon

from app.core.astro_utils import (
    indonesian_weekday,
    make_time_value_from_jd_ut,
    tt_epoch_to_ut_epoch,
    ut_epoch_to_tt_epoch,
)
from app.core.config import (
    HIJRI_MONTHS,
    MABIMS_MIN_ALTITUDE_DEG,
    MABIMS_MIN_ELONGATION_DEG,
    settings,
)
from app.schemas import CalendarConvertResponse, HijriDateInfo, HijriToGregorianResponse
from app.services.moon_service import moon_full_state_at_jd_ut
from app.services.sun_service import sun_rise_transit_set_for_date


def _make_hijri_info(h_year: int, h_month: int, h_day: int, g_date: date) -> HijriDateInfo:
    month_name = HIJRI_MONTHS[h_month - 1]
    return HijriDateInfo(
        year=h_year,
        month=h_month,
        month_name=month_name,
        day=h_day,
        formatted=f"{h_day} {month_name} {h_year} H",
        weekday=indonesian_weekday(g_date),
    )


def _find_mabims_month_start_before(target_date: date) -> tuple[date, date]:
    """Find the Gregorian start date of the enclosing Hijri month under Neo-MABIMS (Jakarta).

    Returns (current_month_start, next_month_start).
    """
    ep_target = Epoch(target_date.year, target_date.month, target_date.day + 0.5)
    ep_tt, _ = ut_epoch_to_tt_epoch(ep_target)

    # Collect candidate New Moons around target_date (roughly -40 to +35 days)
    month_starts: list[date] = []
    seen_jd: set[int] = set()
    for offset in (-65, -35, -5, 25):
        probe_tt = Epoch(ep_tt.jde() + offset)
        nm_tt = Moon.moon_phase(probe_tt, target="new")
        nm_key = int(round(nm_tt.jde()))
        if nm_key in seen_jd:
            continue
        seen_jd.add(nm_key)
        nm_ut, _ = tt_epoch_to_ut_epoch(nm_tt)
        y, m, d = nm_ut.get_date()
        nm_date = date(int(y), int(m), int(d))

        # Check sunset on nm_date (and next day if not yet eligible) in Jakarta
        found_start = None
        for add_day in (0, 1):
            check_date = nm_date + timedelta(days=add_day)
            rts = sun_rise_transit_set_for_date(
                check_date,
                settings.default_latitude,
                settings.default_longitude,
                settings.default_elevation,
                settings.default_timezone,
            )
            sunset_jd = rts["sunset_jd"]
            if sunset_jd is None:
                continue
            if sunset_jd < nm_ut.jde():
                continue
            state = moon_full_state_at_jd_ut(
                sunset_jd,
                settings.default_latitude,
                settings.default_longitude,
                settings.default_elevation,
            )
            alt_mari = float(state["moon_alt_mari_upper"])
            elong_geo = float(state["elong_geo"])
            if alt_mari >= MABIMS_MIN_ALTITUDE_DEG and elong_geo >= MABIMS_MIN_ELONGATION_DEG:
                # Next calendar day is 1st of new Hijri month
                found_start = check_date + timedelta(days=1)
                break
        if found_start is None:
            # Istikmal 30 days: fallback +2 days after ijtima' date
            found_start = nm_date + timedelta(days=2)
        month_starts.append(found_start)

    month_starts = sorted(set(month_starts))
    current_start = month_starts[0]
    next_start = month_starts[-1]
    for i, ms in enumerate(month_starts):
        if ms <= target_date:
            current_start = ms
            if i + 1 < len(month_starts):
                next_start = month_starts[i + 1]
    return current_start, next_start


def convert_gregorian_to_hijri(target_date: date) -> CalendarConvertResponse:
    """Convert Gregorian date to both arithmetical Hijri (PyMeeus) and hisab MABIMS Hijri."""
    jd_ut = Epoch(target_date.year, target_date.month, target_date.day + 0.0).jde()
    # Arithmetical / tabular conversion via PyMeeus
    arith_y, arith_m, arith_d = Epoch.gregorian2moslem(
        target_date.year, target_date.month, target_date.day
    )
    arith_info = _make_hijri_info(int(arith_y), int(arith_m), int(arith_d), target_date)

    # Hisab Neo-MABIMS (Jakarta reference)
    month_start, _next_start = _find_mabims_month_start_before(target_date)
    # Determine which Hijri year/month corresponds to month_start using arithmetical anchor +3 days
    anchor = month_start + timedelta(days=3)
    hm_y, hm_m, _ = Epoch.gregorian2moslem(anchor.year, anchor.month, anchor.day)
    hm_day = (target_date - month_start).days + 1
    if hm_day < 1 or hm_day > 30:
        hisab_info = arith_info
    else:
        hisab_info = _make_hijri_info(int(hm_y), int(hm_m), int(hm_day), target_date)

    note = (
        "arithmetical_hijri menggunakan metode tabular PyMeeus (Epoch.gregorian2moslem). "
        "hisab_mabims_hijri dihitung dari ijtima' dan kriteria Neo-MABIMS (tinggi mar'i ≥ 3°, elongasi ≥ 6.4°) "
        "saat ghurub di Jakarta; selisih ±1 hari dari penetapan resmi pemerintah (sidang isbat) mungkin terjadi."
    )

    return CalendarConvertResponse(
        gregorian_date=target_date.isoformat(),
        weekday=indonesian_weekday(target_date),
        julian_day_ut=round(jd_ut, 6),
        arithmetical_hijri=arith_info,
        hisab_mabims_hijri=hisab_info,
        note=note,
    )


def convert_hijri_to_gregorian(h_year: int, h_month: int, h_day: int) -> HijriToGregorianResponse:
    """Convert Hijri date (tabular/arithmetical) to Gregorian using PyMeeus."""
    g_y, g_m, g_d = Epoch.moslem2gregorian(h_year, h_month, h_day)
    g_date = date(int(g_y), int(g_m), int(g_d))
    jd_ut = Epoch(g_date.year, g_date.month, g_date.day + 0.0).jde()
    return HijriToGregorianResponse(
        hijri=_make_hijri_info(h_year, h_month, h_day, g_date),
        gregorian_date=g_date.isoformat(),
        weekday=indonesian_weekday(g_date),
        julian_day_ut=round(jd_ut, 6),
        method="PyMeeus Epoch.moslem2gregorian (arithmetical/tabular)",
    )
