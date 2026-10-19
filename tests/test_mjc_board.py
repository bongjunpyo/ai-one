from pathlib import Path

import pytest

from pipeline.sources.mjc_board import parse_list, parse_title, parse_view

FIX = Path(__file__).parent / "fixtures" / "mjc"


def test_list_page_rows():
    rows = parse_list((FIX / "board_list_p1.html").read_text(encoding="utf-8"))
    assert len(rows) == 10
    assert rows[0] == {"bbs_mst_idx": "BM0000001768", "data_idx": "BD0000000619",
                       "title": "2026학년도_조기취업형 계약학과 교과과정표(AI뮤직콘텐츠기획..."}


def test_view_page_full_title_and_attachment():
    v = parse_view((FIX / "board_view_BD0000000561.html").read_text(encoding="utf-8"))
    assert v["title"] == "2026학년도 교과과정표_산업경영공학과"
    assert v["attachments"] == [{"attach_idx": "BF0000000691",
                                 "filename": "7_2026학년도 교과과정표_산업경영공학과_최종.pdf"}]


@pytest.mark.parametrize("title, expected", [
    ("2026학년도 교과과정표_산업경영공학과", (2026, "regular", "산업경영공학과")),
    ("2025학년도 교과과정표_뷰티_보건의료정보과", (2025, "regular", "보건의료정보과")),
    ("2023학년도 교과과정표(청소년교육상담과)", (2023, "regular", "청소년교육상담과")),
    ("2026학년도_전공심화 교과과정표_컴퓨터공학과", (2026, "advanced", "컴퓨터공학과")),
    ("2025학년도 전공심화 교과과정표(엔터비즈니스학과)", (2025, "advanced", "엔터비즈니스학과")),
    ("2026학년도_조기취업형 계약학과 교과과정표(헤어･메이크업과)", (2026, "contract", "헤어･메이크업과")),
    ("2025학년도 자유전공학부 자유전공학과 교과과정", (2025, "regular", "자유전공학부 자유전공학과")),
    ("2025학년도 경영·휴먼라이프학부 자유전공학과 교과과정", (2025, "regular", "경영·휴먼라이프학부 자유전공학과")),
    ("2020학년도 전공심화과정 교과과정표(컴퓨터공학과)", (2020, "advanced", "컴퓨터공학과")),
])
def test_title_parsing(title, expected):
    t = parse_title(title)
    assert (t["year"], t["program"], t["unit"]) == expected


def test_non_curriculum_title_is_none():
    assert parse_title("2026학년도 학사일정 안내") is None
