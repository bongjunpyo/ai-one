from pathlib import Path

from pipeline.sources.mjc_curricula import build_curriculum, dept_id_for

FIX = Path(__file__).parent / "fixtures" / "mjc"
UNITS = {"regular": {"itc": ["정보통신공학과"], "hair": ["뷰티매니지먼트과 헤어디자인전공", "헤어디자인전공"]},
         "advanced": {"itc": ["정보통신공학과"]}}


def test_dept_id_by_program():
    assert dept_id_for("mjc", "regular", "정보통신공학과", UNITS) == ("mjc-itc", True)
    assert dept_id_for("mjc", "advanced", "정보통신공학과", UNITS) == ("mjc-adv-itc", True)


def test_unit_alias_and_spacing_resolve_to_same_slug():
    assert dept_id_for("mjc", "regular", "헤어디자인전공", UNITS) == ("mjc-hair", True)
    assert dept_id_for("mjc", "regular", "뷰티매니지먼트과헤어디자인전공", UNITS) == ("mjc-hair", True)


def test_unmapped_unit_falls_back_and_is_flagged():
    assert dept_id_for("mjc", "contract", "AI콘텐츠융합과", UNITS) == ("mjc-con-ai콘텐츠융합과", False)


def test_build_curriculum_from_real_pdf():
    entry = {"year": 2026, "program": "regular", "unit": "정보통신공학과", "title": "t",
             "data_idx": "BD1", "sha256": "x", "file": "2026/regular/정보통신공학과_BF1.pdf"}
    cur, issues = build_curriculum("mjc", entry, FIX / "2026_regular_정보통신공학과.pdf", UNITS)
    assert issues == []
    assert (cur["dept_id"], cur["entry_year"], cur["program"], cur["years"]) == ("mjc-itc", 2026, "regular", 3)
    assert len(cur["courses"]) == 26
    assert cur["courses"][0]["course_id"] == "mjc-itc-인터넷프로그래밍"
    assert "dept_name" not in cur["courses"][0]          # 학과 정보는 교육과정 수준에만
