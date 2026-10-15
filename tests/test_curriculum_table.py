from pipeline.curriculum import parse_rows

# 2026학년도 명지 교과과정표 정보통신공학과 PDF에서 pdfplumber로 뽑은 실제 행
H1 = ['구분', '수업연한', '학과명', '편성학점', '편성학년', '편성학기', '총시간', '이론시간', '실습시간', '교과목명',
      '이수구분', '전공기초', 'AID기반', '클러스터기반(혁신교육적용)', None, None, '교과목 구분', None, None, None,
      '관련 핵심역량(ACT)', '비고']
H2 = [None] * 13 + ['트랙', '나노', '마이크로', 'NCS기반', 'MJC기반', '직무기저', '일반', None, None]
R1 = ['본과정', '3년제', '정보통신공학과', '3', '1학년', '1학기', '3', '0', '3', '인터넷프로그래밍', '전공과정', '○', '',
      '', '', 'M4', '■', '', '', '', '창의와 융합', '시스템응용SW개발엔지니어']
R2 = ['본과정', '3년제', '정보통신공학과', '3', '1학년', '1학기', '3', '0', '3', '디지털공학개론', '전공과정', '○', '',
      '', '', 'M3', '', '', '■', '', '창의와 융합', '시스템관리· 운용엔지니어']


def test_course_fields_from_named_columns():
    courses, issues = parse_rows([H1, H2, R1])
    assert issues == []
    c = courses[0]
    assert (c["name"], c["year"], c["semester"], c["credits"], c["category"]) == ("인터넷프로그래밍", 1, 1, 3, "전공")
    assert (c["theory_hours"], c["practice_hours"]) == (0, 3)


def test_second_header_row_flags():
    courses, _ = parse_rows([H1, H2, R1, R2])
    assert courses[0]["ncs"] is True and courses[1]["ncs"] is False


def test_talent_type_label_cleaned():
    courses, _ = parse_rows([H1, H2, R2])
    assert courses[0]["talent_type"] == "시스템관리·운용엔지니어"


def test_dept_meta_from_rows():
    courses, _ = parse_rows([H1, H2, R1])
    assert (courses[0]["dept_name"], courses[0]["years"]) == ("정보통신공학과", 3)


def test_table_without_header_is_reported():
    courses, issues = parse_rows([R1])
    assert courses == [] and issues == ["header not found"]


def test_unparsable_semester_is_reported_not_guessed():
    bad = R1[:5] + ['계절학기'] + R1[6:]
    courses, issues = parse_rows([H1, H2, bad])
    assert courses[0]["semester"] is None
    assert any("semester" in i for i in issues)


def test_blank_rows_skipped():
    courses, _ = parse_rows([H1, H2, [None] * len(R1), R1])
    assert len(courses) == 1


import pytest


def _with(semester=None, category=None):
    r = list(R1)
    if semester is not None:
        r[5] = semester
    if category is not None:
        r[10] = category
    courses, issues = parse_rows([H1, H2, r])
    return courses[0], issues


@pytest.mark.parametrize("raw, sem, session", [
    ("1학기(하계)", 1, "summer"), ("2학기(동계)", 2, "winter"), ("하계", 1, "summer"), ("동계", 2, "winter"),
])
def test_seasonal_session(raw, sem, session):
    c, issues = _with(semester=raw)
    assert (c["semester"], c["session"], issues) == (sem, session, [])


@pytest.mark.parametrize("raw", ["1,2학기", "1, 2학기", "1학기,2학기", "1/2학기"])
def test_offered_both_semesters_placed_first(raw):
    c, issues = _with(semester=raw)
    assert (c["semester"], c["offered_semesters"], issues) == (1, [1, 2], [])


def test_regular_semester_has_no_session():
    c, _ = _with()
    assert (c["session"], c["offered_semesters"]) == (None, [1])


@pytest.mark.parametrize("raw", ["전공(교직)과정", "전공(교 직)과정", "교직(전공)과정", "교직(전 공)과정"])
def test_major_teaching_course(raw):
    c, issues = _with(category=raw)
    assert (c["category"], c["teaching"], issues) == ("전공", True, [])


def test_teaching_only_course():
    c, issues = _with(category="교직과정")
    assert (c["category"], c["teaching"], issues) == ("교직", True, [])
