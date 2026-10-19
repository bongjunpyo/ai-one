from pipeline.sources.moe import match_moe

UNITS = {"regular": {"droneinfo": ["드론정보공학과"], "cse": ["컴퓨터보안공학과"]},
         "advanced": {"cse": ["컴퓨터보안공학과"]}, "contract": {"ai-bigdata": ["AI·빅데이터학과"]}}
COURSES = {"mjc-cse": {"mjc-cse-운영체제", "mjc-cse-시스템보안"}, "mjc-droneinfo": {"mjc-droneinfo-드론개론"},
           "mjc-con-ai-bigdata": {"mjc-con-ai-bigdata-빅데이터개론"}}


def _row(program, unit, course, desc):
    return {"학교명": "명지전문대학", "학부특성명": program, "학부·과(전공)명": unit, "교육과정": course,
            "교과목해설": desc, "학점": "3", "이수구분": "전공"}


def test_matches_by_program_unit_and_course_slug():
    rows = [_row("일반과정", "컴퓨터보안공학과", "운영체제", "프로세스와 메모리 관리를 학습한다.")]
    out, rep = match_moe(rows, UNITS, COURSES)
    assert out["mjc-cse-운영체제"]["description"] == "프로세스와 메모리 관리를 학습한다."
    assert rep["matched"] == 1


def test_unit_name_variants():
    rows = [_row("일반과정", "드론정보공학과(2년제)", "드론개론", "드론 기초"),
            _row("계약학과", "AI・빅데이터학과", "빅데이터개론", "빅데이터 기초")]
    out, _ = match_moe(rows, UNITS, COURSES)
    assert set(out) == {"mjc-droneinfo-드론개론", "mjc-con-ai-bigdata-빅데이터개론"}


def test_empty_description_and_unknown_course_reported():
    rows = [_row("일반과정", "컴퓨터보안공학과", "시스템보안", ""),
            _row("일반과정", "컴퓨터보안공학과", "없는과목", "설명")]
    out, rep = match_moe(rows, UNITS, COURSES)
    assert out == {}
    assert (rep["no_description"], rep["course_not_found"]) == (1, 1)


def test_other_schools_ignored():
    rows = [dict(_row("일반과정", "컴퓨터보안공학과", "운영체제", "x"), 학교명="다른대학")]
    assert match_moe(rows, UNITS, COURSES)[0] == {}
