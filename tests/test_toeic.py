"""한국TOEIC위원회 시험일정 페이지 → 토익 정기시험 회차."""
from pathlib import Path

import pytest

from pipeline.sources.toeic import ToeicError, merge_rounds, parse_schedule

FIX = Path(__file__).parent / "fixtures"


def test_page_rows_become_single_phase_rounds():
    rounds = parse_schedule((FIX / "toeic_schedule.html").read_text(encoding="utf-8"))
    assert rounds[0] == {
        "impl_year": 2026, "impl_seq": 581, "qualgb": None, "description": "TOEIC 정기시험 (2026년 제581회)",
        "written_reg": ["2026-09-14", "2026-10-19"], "written_reg_extra": ["2026-10-21", "2026-10-28"],
        "written_exam": ["2026-10-31", "2026-10-31"], "written_pass": "2026-11-10",
        "practical_reg": None, "practical_exam": None, "practical_pass": None}


def test_round_without_special_registration_and_result_next_year():
    r = parse_schedule((FIX / "toeic_schedule.html").read_text(encoding="utf-8"))[1]
    assert (r["impl_year"], r["impl_seq"], r["written_reg_extra"], r["written_pass"]) == (2026, 586, None, "2027-01-06")


def test_page_without_rounds_stops():
    # 표 구조가 바뀌어 한 줄도 못 읽으면 빈 파일로 덮지 않는다
    with pytest.raises(ToeicError):
        parse_schedule("<html><body><table><tbody></tbody></table></body></html>")


def test_merge_keeps_past_rounds_and_takes_new_values():
    # 페이지는 앞으로의 회차만 보여 준다 → 지난 회차는 저장본에서 유지, 같은 회차는 페이지 값으로
    old = [{"impl_seq": 580, "written_pass": "2026-11-03"}, {"impl_seq": 581, "written_pass": "2026-11-09"}]
    new = [{"impl_seq": 582, "written_pass": "2026-11-17"}, {"impl_seq": 581, "written_pass": "2026-11-10"}]
    assert merge_rounds(old, new) == [{"impl_seq": 580, "written_pass": "2026-11-03"},
                                      {"impl_seq": 581, "written_pass": "2026-11-10"},
                                      {"impl_seq": 582, "written_pass": "2026-11-17"}]
