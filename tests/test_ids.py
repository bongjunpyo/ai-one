from pathlib import Path

from pipeline.curriculum import parse_pdf
from pipeline.ids import assign_course_ids, course_slug

FIX = Path(__file__).parent / "fixtures" / "mjc"


def test_roman_suffix_and_separators():
    assert course_slug("프로그래밍언어실습Ⅰ") == "프로그래밍언어실습1"
    assert course_slug("합주실기 IV") == "합주실기4"


def test_paren_content_kept():
    assert course_slug("프로그램개발과평가(캡스톤디자인)") == "프로그램개발과평가캡스톤디자인"


def test_duplicate_names_get_suffix_in_schedule_order():
    cs = [{"name": "현장실습", "year": 2, "semester": 2}, {"name": "현장실습", "year": 2, "semester": 1}]
    ids = [c["course_id"] for c in assign_course_ids("mjc-x", cs)]
    assert ids == ["mjc-x-현장실습-2", "mjc-x-현장실습"]


def test_real_pdf_ids():
    # 해커톤 2026 id와 대조 완료(2026-10-15, 34개 학과 중 33개 동일 · 실용음악 Ensemble I→1 규칙 변경)
    courses, _ = parse_pdf(FIX / "2026_regular_정보통신공학과.pdf")
    ids = [c["course_id"] for c in assign_course_ids("mjc-itc", courses)]
    assert ids[:3] == ["mjc-itc-인터넷프로그래밍", "mjc-itc-프로그래밍언어실습", "mjc-itc-디지털공학개론"]
    assert len(set(ids)) == len(ids)
