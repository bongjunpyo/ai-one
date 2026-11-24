"""DATA-02 — 공지 · 학사일정 적재(pipeline.load.load_notices). 가짜 공지로 확인한다."""
from datetime import date

from sqlalchemy import text

from pipeline.load import load_notices

N = [{"school_id": "mjc", "source": "academic", "data_idx": "BD1", "title": "수강신청 안내", "body": "본문", "attachments": ["시간표.xlsx"],
      "images": 0, "url": "https://example.com/1", "author": "학사지원팀", "posted_on": "2026-11-18", "pinned": True},
     {"school_id": "mjc", "source": "notice", "data_idx": "BD2", "title": "그림 공지", "body": "", "attachments": [],
      "images": 1, "url": "https://example.com/2", "author": None, "posted_on": "2026-11-01", "pinned": False}]
S = [{"school_id": "mjc", "source": "schedule", "data_idx": "2026-09-02-aa", "title": "2학기 수강신청변경기간",
      "starts_on": "2026-09-02", "ends_on": "2026-09-07", "url": "https://example.com/s"}]


def _school(c):
    c.execute(text("INSERT INTO schools (school_id, name, school_type) VALUES ('mjc', '명지전문대학', 'junior_college') "
                   "ON CONFLICT DO NOTHING"))


def test_load_notices_upserts_and_appends_attachment_names(engine):
    with engine.begin() as c:
        _school(c)
        stats = load_notices(c, "mjc", N, S)
        assert stats == {"notices": 2, "schedule_items": 1, "stale_schedule_removed": 0}
        rows = {r.data_idx: r for r in c.execute(text("SELECT * FROM school_notices"))}
        assert rows["BD1"].body == "본문\n첨부: 시간표.xlsx" and rows["BD1"].posted_on == date(2026, 11, 18)
        assert rows["BD2"].body == "" and rows["BD2"].author is None
        sch = rows["2026-09-02-aa"]
        assert (sch.source, sch.starts_on, sch.ends_on, sch.posted_on) == ("schedule", date(2026, 9, 2), date(2026, 9, 7), None)


def test_load_notices_twice_updates_and_drops_stale_schedule_only(engine):
    with engine.begin() as c:
        _school(c)
        load_notices(c, "mjc", N, S)
        changed = [{**N[0], "title": "수강신청 안내(수정)"}]                # 두 번째에는 BD2가 수집 범위 밖
        stats = load_notices(c, "mjc", changed, [{**S[0], "data_idx": "2026-09-02-bb", "title": "바뀐 일정"}])
        assert stats == {"notices": 1, "schedule_items": 1, "stale_schedule_removed": 1}
        got = dict(c.execute(text("SELECT data_idx, title FROM school_notices")).all())
        assert got == {"BD1": "수강신청 안내(수정)", "BD2": "그림 공지", "2026-09-02-bb": "바뀐 일정"}   # 옛 공지는 남는다
