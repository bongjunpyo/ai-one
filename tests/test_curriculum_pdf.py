import json
from pathlib import Path

from pipeline.curriculum import parse_pdf

FIX = Path(__file__).parent / "fixtures" / "mjc"


def test_real_pdf_matches_previous_extraction():
    courses, issues = parse_pdf(FIX / "2026_regular_정보통신공학과.pdf")
    assert issues == []
    # 해커톤 추출값 28과목·81학점 = PDF 26과목·78학점 + 주입 과목(인성채플 1·성경과삶 2).
    # 주입 과목은 PDF에 없고 data/schools/mjc.json 졸업요건(required_courses)이 관리한다.
    assert len(courses) == 26
    assert sum(c["credits"] for c in courses) == 78
    assert courses[0]["name"] == "인터넷프로그래밍"
