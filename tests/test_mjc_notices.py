"""DATA-02 — 명지 공지사항 · 학사공지 · 학사일정 수집기 (fixture는 2026-11-24에 한 번 저장한 학교 홈페이지 조각)."""
from datetime import date
from pathlib import Path

from pipeline.sources import mjc_notices as mn

FX = Path(__file__).parent / "fixtures" / "mjc"


def _fx(name: str) -> str:
    return (FX / name).read_text(encoding="utf-8")


def test_parse_list_rows_with_author_date_and_pinned():
    rows = mn.parse_list(_fx("notice_list_p1.html"))
    assert len(rows) == 14                                   # 고정 공지 4 + 일반 10
    assert sum(r["pinned"] for r in rows) == 4
    first = rows[0]
    assert first == {"bbs_mst_idx": "BM0000000025", "data_idx": "BD0050388104", "pinned": True,
                     "title": "2026학년도 동계 계절학기 수강신청 안내", "author": "학사지원팀",
                     "posted_on": date(2026, 11, 18)}
    last = rows[-1]
    assert last["pinned"] is False and last["posted_on"] == date(2026, 9, 2) and last["author"] == "학사지원팀"


def test_parse_view_title_meta_and_body_text():
    v = mn.parse_view(_fx("notice_view.html"))
    assert v["title"] == "2026학년도 동계 계절학기 수강신청 안내"
    assert v["author"] == "학사지원팀" and v["posted_on"] == date(2026, 11, 18)
    assert "수강신청시스템 바로가기" in v["body"] and "https://sg.mjc.ac.kr" in v["body"]
    assert "<" not in v["body"] and "&nbsp;" not in v["body"] and "function" not in v["body"]
    assert v["images"] == 1                                   # 본문이 그림인 공지 — 글자로는 못 읽는다
    assert v["attachments"][0] == "2026학년도 동계 계절학기 시간표.xlsx" and len(v["attachments"]) == 3


def test_html_to_text_keeps_line_breaks_and_table_cells():
    t = mn.html_to_text("<p>가&nbsp;나</p><p><br></p><table><tr><td>기간</td><td>9.1 ~ 9.7</td></tr></table><script>x()</script>")
    assert t == "가 나\n기간 9.1 ~ 9.7"


def test_parse_schedule_items():
    items = mn.parse_schedule(_fx("schedule.html"))
    assert len(items) == 28
    assert items[0] == {"title": "2026학년도 2학기 개시일", "starts_on": date(2026, 9, 1), "ends_on": date(2026, 9, 1)}
    assert {"title": "2학기 수강신청변경기간", "starts_on": date(2026, 9, 2), "ends_on": date(2026, 9, 7)} in items
    assert items[-1]["starts_on"] == date(2027, 2, 26)


def test_schedule_key_is_stable_and_distinct():
    a = {"title": "2026학년도 2학기 개시일", "starts_on": date(2026, 9, 1), "ends_on": date(2026, 9, 1)}
    b = {**a, "title": "2026학년도 2학기 개강일"}
    assert mn.schedule_key(a) == mn.schedule_key(dict(a)) and mn.schedule_key(a) != mn.schedule_key(b)
    assert mn.schedule_key(a).startswith("2026-09-01-")


def test_collect_stops_at_since_and_skips_pinned_duplicates(tmp_path):
    """고정 공지는 모든 쪽에 다시 나온다 — 한 번만 받고, 일반 글이 since보다 오래되면 멈춘다."""
    lst, view = _fx("notice_list_p1.html"), _fx("notice_view.html")
    calls = []

    def get(url: str) -> str:
        calls.append(url)
        return lst if "list.do" in url else view

    out = mn.collect({"academic": ("169", "BM0000000025")}, since=date(2026, 10, 1), raw_dir=tmp_path, get=get, delay=0)
    lists = [u for u in calls if "list.do" in u]
    assert len(lists) == 1                                     # 1쪽의 마지막 일반 글이 9-02라 2쪽은 안 받는다
    ids = [n["data_idx"] for n in out]
    assert len(ids) == len(set(ids))
    assert all(n["posted_on"] >= "2026-10-01" or n["pinned"] for n in out)
    n = out[0]
    assert n["source"] == "academic" and n["school_id"] == "mjc"
    assert n["url"] == "https://www.mjc.ac.kr/bbs/data/view.do?menu_idx=169&bbs_mst_idx=BM0000000025&data_idx=BD0050388104"
    assert (tmp_path / "academic" / "BD0050388104.html").exists()


def test_report_counts():
    notices = [{"source": "notice", "body": "글", "images": 0, "posted_on": "2026-11-01"},
               {"source": "notice", "body": "", "images": 2, "posted_on": "2026-10-01"},
               {"source": "academic", "body": "글", "images": 1, "posted_on": "2026-09-01"}]
    r = mn.report(notices, [{}] * 3)
    assert r["notices"] == 3 and r["by_source"] == {"academic": 1, "notice": 2} and r["schedule"] == 3
    assert r["empty_body"] == 1 and r["with_images"] == 2 and r["posted"] == ["2026-09-01", "2026-11-01"]


def test_collect_schedule_gets_each_term_once_and_dedupes():
    calls = []

    def get(url: str) -> str:
        calls.append(url)
        return _fx("schedule.html")

    out = mn.collect_schedule([(2026, 1), (2026, 2)], get=get, delay=0)
    assert calls == ["https://www.mjc.ac.kr/collegeService/schedule.do?menu_idx=104&year=2026&hakgi=1",
                     "https://www.mjc.ac.kr/collegeService/schedule.do?menu_idx=104&year=2026&hakgi=2"]
    assert len(out) == 26 and out[0]["source"] == "schedule" and out[0]["starts_on"] == "2026-09-01"   # 28줄 중 달에 걸친 일정 2개는 두 달에 다 나온다
    assert [o["starts_on"] for o in out] == sorted(o["starts_on"] for o in out)
