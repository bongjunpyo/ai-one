import numpy as np

from pipeline.embed import course_text, evaluate, subject_text

GROUPS = [{"name": "정보시스템 기반 기술", "items": [
    {"major": "시스템 분석", "detail": "운영체제", "subdetail": "1. 프로세스"},
    {"major": "시스템 분석", "detail": "네트워크", "subdetail": "1. OSI 7계층"},
]}, {"name": "데이터베이스 활용", "items": [{"major": "SQL", "detail": "DDL", "subdetail": ""}]}]


def test_course_text_with_and_without_description():
    assert course_text({"name": "운영체제", "description": "프로세스와 메모리"}) == "운영체제: 프로세스와 메모리"
    assert course_text({"name": "운영체제", "description": None}) == "운영체제"


def test_subject_text_uses_only_matching_criteria_group():
    t = subject_text("정보처리산업기사", {"name": "정보시스템 기반 기술", "phase": "written"}, GROUPS)
    assert t == "정보처리산업기사 정보시스템 기반 기술: 시스템 분석, 운영체제, 네트워크"


def test_subject_text_without_criteria():
    assert subject_text("전기기사", {"name": "전기자기학", "phase": "written"}, []) == "전기기사 전기자기학"


def _unit(*v):
    a = np.array(v, dtype=np.float32)
    return a / np.linalg.norm(a)


def test_evaluate_ranks_linked_course_and_proposes_new_candidates():
    courses = {"d": ["c-os", "c-net", "c-art"]}
    cvec = {"c-os": _unit(1, 0.1), "c-net": _unit(0.9, 0.3), "c-art": _unit(0, 1)}
    svec = {("x", "written:1"): _unit(1, 0)}
    dept_certs = {"d": {"x"}}
    subjects = {"x": [{"phase": "written", "ord": 1, "name": "s"}]}
    links = [{"dept_id": "d", "course_id": "c-os", "cert_id": "x", "subject": "written:1"}]
    r = evaluate(courses, cvec, svec, dept_certs, subjects, links, top_k=2, min_z=0.5)
    assert r["linked_in_top_k"] == 1 and r["linked_total"] == 1
    assert [c["course_id"] for c in r["candidates"]] == ["c-net"]   # 기존 연결 아님 + 상위 2 + 학과 안 z 0.5 이상
    assert r["candidates"][0]["rank"] == 2
