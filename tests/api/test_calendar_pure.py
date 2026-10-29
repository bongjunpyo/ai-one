"""BE-08 순수 함수 — 날짜별 겹침(명세 B3) · 회차 응시일. DB 없이 돈다."""

from datetime import date, timedelta
from types import SimpleNamespace

from sqlalchemy.dialects.postgresql import Range

from server.services.calendar import EventSpan, day_loads, default_key_date, key_date_in_round

D = date.fromisoformat


def span(start: str | None = None, end: str | None = None, key: str | None = None) -> EventSpan:
    return EventSpan(period=(D(start), D(end)) if start and end else None, key_date=D(key) if key else None)


def by_date(days):
    return {d["date"]: d for d in days}


def test_two_overlapping_periods_level_2():
    days = by_date(day_loads([span("2026-11-01", "2026-11-10"), span("2026-11-05", "2026-11-20")],
                             D("2026-11-01"), D("2026-11-30")))
    assert days["2026-11-04"] == {"date": "2026-11-04", "load": 1, "level": 1, "key_dates": 0}
    assert days["2026-11-05"]["load"] == 2 and days["2026-11-05"]["level"] == 2
    assert days["2026-11-11"]["load"] == 1


def test_six_overlapping_capped_at_4():
    days = by_date(day_loads([span("2026-11-01", "2026-11-30")] * 6, D("2026-11-15"), D("2026-11-15")))
    assert days["2026-11-15"]["load"] == 6 and days["2026-11-15"]["level"] == 4


def test_key_date_counted_separately_not_in_load():
    days = by_date(day_loads([span(key="2026-11-07"), span("2026-10-19", "2026-11-06", "2026-11-07")],
                             D("2026-11-06"), D("2026-11-07")))
    assert days["2026-11-07"] == {"date": "2026-11-07", "load": 0, "level": 0, "key_dates": 2}
    assert days["2026-11-06"] == {"date": "2026-11-06", "load": 1, "level": 1, "key_dates": 0}


def test_period_end_inclusive():
    days = by_date(day_loads([span("2026-10-20", "2026-10-31")], D("2026-10-19"), D("2026-11-01")))
    assert days["2026-10-19"]["load"] == 0
    assert days["2026-10-20"]["load"] == 1
    assert days["2026-10-31"]["load"] == 1
    assert days["2026-11-01"]["load"] == 0


def test_days_cover_whole_range():
    start = D("2026-10-01")
    days = day_loads([], start, start + timedelta(days=91))
    assert len(days) == 92
    assert [d["date"] for d in days] == [(start + timedelta(days=i)).isoformat() for i in range(92)]
    assert all(d == {"date": d["date"], "load": 0, "level": 0, "key_dates": 0} for d in days)


def rnd(written_exam=None, practical_exam=None):
    """DB처럼 [시작, 끝+1) daterange."""
    def dr(s, e):
        return Range(D(s), D(e) + timedelta(days=1), bounds="[)")
    return SimpleNamespace(written_exam=dr(*written_exam) if written_exam else None,
                           practical_exam=dr(*practical_exam) if practical_exam else None)


def test_default_key_date_is_exam_start_of_phase():
    r = rnd(("2026-08-07", "2026-09-01"), ("2026-10-24", "2026-11-13"))
    assert default_key_date(r, "written") == D("2026-08-07")
    assert default_key_date(r, "practical") == D("2026-10-24")
    assert default_key_date(rnd(written_exam=("2026-08-07", "2026-09-01")), "practical") is None


def test_key_date_in_round_both_ends_inclusive():
    r = rnd(practical_exam=("2026-10-24", "2026-11-13"))
    assert key_date_in_round(r, "practical", D("2026-10-24"))
    assert key_date_in_round(r, "practical", D("2026-11-13"))
    assert not key_date_in_round(r, "practical", D("2026-11-14"))
    assert not key_date_in_round(r, "practical", D("2026-10-23"))
    assert key_date_in_round(r, "written", D("2030-01-01"))      # 그 단계 시험일이 없으면 검사할 게 없다
