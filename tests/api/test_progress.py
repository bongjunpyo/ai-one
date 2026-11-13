"""BE-09 이수 과목 · 졸업요건 진행률 — 계획서 BE-09 테스트 표 + 결정 13(지정 교양필수 학기 미정 과목).
졸업요건은 data/schools/mjc.json — 학교 「2025 · 2026학년도 졸업사정 원칙」(졸업하는 해 기준, 2022 입학부터):
일반 3년제 전공 66 · 지정 교양필수 3(인성채플 1 + 성경과삶 2) · 이수 학기 6 / 2년제 45 · 3 · 4 / 전공심화 1년제 전공 18 · 2년제 42.
교양 학점(3년제 10 · 2년제 6)은 교양 교육과정표가 있는 2025 입학부터 판정(C42) — 2022 ~ 2024 입학은 안내만.
mjc-itc 2026 교과과정의 1-1 전공 과목은 모두 3학점.
"""
from sqlalchemy import select

from server.db.models import Course, Curriculum, User, UserCourse
from server.services.progress import grad_progress
from tests.api.conftest import schema_required, signup_and_login

ITC_1_1 = ["mjc-itc-인터넷프로그래밍", "mjc-itc-프로그래밍언어실습", "mjc-itc-디지털공학개론", "mjc-itc-정보통신개론"]
ITC_1_2 = "mjc-itc-c언어1"                    # 과목명 C언어I → id는 소문자 · 로마 숫자는 아라비아 숫자
ONLY_2025 = "mjc-itc-전자계산기구조"            # 2025 교육과정에만 있는 과목
REQUIRED = ["mjc-itc-인성채플", "mjc-itc-성경과삶"]


def user_of(db, me) -> User:
    return db.get_one(User, me["user_id"])


def complete(db, user: User, course_ids: list[str]) -> None:
    """이수(completed)로 저장. 이수 학기는 과목의 학년 · 학기 (어느 교육과정이든 같은 이름이면 같은 학년 · 학기로 본다)."""
    for cid in course_ids:
        c = db.scalars(select(Course).join(Curriculum).where(Course.course_id == cid)
                       .order_by(Curriculum.entry_year.desc())).first()
        db.add(UserCourse(user_id=user.user_id, course_id=cid, status="completed",
                          taken_year=c.year, taken_semester=c.semester))
    db.commit()


def item(p: dict, key: str) -> dict:
    return next(i for i in p["items"] if i["key"] == key)


# ── 진행률 계산 (서비스) ─────────────────────────────────

def test_progress_major_min_sum(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, ITC_1_1)
    p = grad_progress(db, u)
    assert item(p, "major_min") == {"key": "major_min", "label": "전공 학점", "required": 66, "done": 12, "ok": False}
    assert (p["rule"]["years"], p["rule"]["entry_year_from"], p["rule"]["checked_at"]) == (3, 2025, "2026-11-04")
    assert "2026학년도 졸업사정 원칙" in p["rule"]["source"]
    assert [i["key"] for i in p["items"]] == ["major_min", "liberal_min", "liberal_required_min", "min_semesters"]
    assert {"label": "총 졸업학점", "note": "110학점. 일반선택이 데이터에 없어 판정하지 않음"} in p["advisory"]


def test_progress_min_semesters_counts_distinct_terms(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, ITC_1_1[:2] + [ITC_1_2])
    assert item(grad_progress(db, u), "min_semesters") == {"key": "min_semesters", "label": "이수 학기",
                                                           "required": 6, "done": 2, "ok": False}


def test_progress_required_courses_fill_liberal_not_semesters(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, REQUIRED)
    p = grad_progress(db, u)
    assert item(p, "liberal_required_min") == {"key": "liberal_required_min", "label": "지정 교양필수 (인성채플 · 성경과삶)",
                                               "required": 3, "done": 3, "ok": True}
    assert item(p, "min_semesters")["done"] == 0              # 학기 미정 과목은 이수 학기에 안 센다


def test_progress_liberal_credits_judged_from_2025_entry(client, db):
    """C42 — 교양 교육과정표(2025 · 2026)로 교양 과목이 들어온 2025 입학부터 교양 학점을 판정한다.
    지정 교양필수(인성채플 1 · 성경과삶 2) · 공통 교양(의사소통능력 2) · 학과 교양(IT의사소통능력 2)을 모두 센다. 전공은 안 센다."""
    u = user_of(db, signup_and_login(client, entry_year=2025))
    complete(db, u, REQUIRED + ["mjc-itc-의사소통능력", "mjc-itc-it의사소통능력", ITC_1_1[0]])
    p = grad_progress(db, u)
    assert item(p, "liberal_min") == {"key": "liberal_min", "label": "교양 학점", "required": 10, "done": 7, "ok": False}
    assert item(p, "liberal_required_min")["done"] == 3
    assert [i["key"] for i in p["items"]] == ["major_min", "liberal_min", "liberal_required_min", "min_semesters"]
    assert "교양 학점" not in {a["label"] for a in p["advisory"]}


def test_progress_liberal_credits_2y_is_six(client, db):
    u = user_of(db, signup_and_login(client, dept_id="mjc-skysvc", entry_year=2025))
    complete(db, u, ["mjc-skysvc-인성채플", "mjc-skysvc-성경과삶", "mjc-skysvc-의사소통능력", "mjc-skysvc-수리능력"])  # 1+2+2+2
    assert item(grad_progress(db, u), "liberal_min") == {"key": "liberal_min", "label": "교양 학점", "required": 6,
                                                         "done": 7, "ok": True}


def test_progress_2024_entry_uses_school_rule(client, db):
    """11-02 — 규칙이 2026 입학부터라 2024 학번은 '자료 없음'이었다. 졸업사정 원칙은 졸업하는 해 기준이라
    지금 재학생(2026년 2월 이후 졸업)은 학번과 상관없이 같은 값."""
    u = user_of(db, signup_and_login(client, entry_year=2024))
    p = grad_progress(db, u)
    assert [(i["key"], i["required"]) for i in p["items"]] == [("major_min", 66), ("liberal_required_min", 3),
                                                             ("min_semesters", 6)]
    # 2024학년도 교양표가 없어 그해 들은 교양을 체크할 수 없다 — 교양 학점은 안내만 (C42)
    assert (p["rule"]["entry_year_from"], p["rule"]["checked_at"]) == (2022, "2026-11-04")
    assert {"label": "교양 학점", "note": "10학점 이상(지정 교양필수 3학점 포함). 2024학년도 이전 교양 교육과정표가 없어 "
                                    "판정하지 않음"} in p["advisory"]


def test_progress_rule_years_follow_entry_curriculum(client, db):
    """C31 — 드론정보 2024 교육과정은 3학년까지(3년제), 2026은 2년제. 학과의 최신 수업연한(2)으로 고르면 2024 학번에
    2년제 규칙(전공 45)이 붙는다."""
    old = user_of(db, signup_and_login(client, dept_id="mjc-droneinfo", entry_year=2024))
    assert item(grad_progress(db, old), "major_min")["required"] == 66
    new = user_of(db, signup_and_login(client, email="t2@mjc.ac.kr", dept_id="mjc-droneinfo", entry_year=2026))
    assert item(grad_progress(db, new), "major_min")["required"] == 45


def test_progress_without_rule_advisory(client, db):
    u = user_of(db, signup_and_login(client))
    u.entry_year = 2021                                       # 규칙(2022~)보다 앞선 입학 — 가입으로는 못 만드는 값
    p = grad_progress(db, u)
    assert p == {"rule": {}, "items": [],
                 "advisory": [{"label": "졸업요건", "note": "입학년도에 맞는 졸업요건이 없어요"}]}


def test_progress_advanced_2y_judges_major_only(client, db):
    """전공심화 2년제 = 전공 42 · 교양 9 · 총 55 (졸업사정 원칙). 일반 2년제 규칙(전공 45)이 붙지 않는다.
    교양필수는 전문학사 때 이수했으면 인정이라 판정하지 않고 안내만."""
    p = grad_progress(db, user_of(db, signup_and_login(client, dept_id="mjc-adv-beauty")))
    assert [(i["key"], i["required"]) for i in p["items"]] == [("major_min", 42)]
    assert (p["rule"]["years"], p["rule"]["entry_year_from"]) == (2, 2022)
    assert {a["label"] for a in p["advisory"]} >= {"총 졸업학점", "교양 학점", "졸업사정 원칙"}


def test_progress_advanced_1y_major_18(client, db):
    p = grad_progress(db, user_of(db, signup_and_login(client, dept_id="mjc-adv-itc")))
    assert [(i["key"], i["required"]) for i in p["items"]] == [("major_min", 18)]


def test_progress_advanced_without_rule_note(client, db):
    """규칙이 없으면 안내는 입학년도가 아니라 과정 탓 (리뷰 11-02 — '입학년도에 맞는'이라고 하면 학생이 입학년도를 바꿔 본다)."""
    u = user_of(db, signup_and_login(client, dept_id="mjc-adv-beauty"))
    u.entry_year = 2021
    assert grad_progress(db, u) == {"rule": {}, "items": [],
                                    "advisory": [{"label": "졸업요건", "note": "전공심화 과정의 졸업요건 자료가 아직 없어요"}]}


def test_progress_ignores_other_curriculum(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, [ONLY_2025])
    p = grad_progress(db, u)
    assert item(p, "major_min")["done"] == 0
    assert item(p, "min_semesters")["done"] == 0


# ── 경로 /me/courses · /me/progress ─────────────────────

C = "/api/v1/me/courses"


def put(client, items):
    return client.put(C, json={"items": items})


def done(*ids):
    return [{"course_id": i, "status": "completed"} for i in ids]


def test_courses_require_login(client, db):
    assert client.get(C).status_code == 401
    assert put(client, []).status_code == 401
    assert client.get("/api/v1/me/progress").status_code == 401


def test_put_replaces_all(client, db):
    signup_and_login(client)
    r = put(client, done(*ITC_1_1))
    assert r.status_code == 200, r.text
    assert len(client.get(C).json()["items"]) == 4
    r = put(client, done(ITC_1_1[0], REQUIRED[0]))
    assert r.status_code == 200, r.text
    items = client.get(C).json()["items"]
    assert items == [                                           # 학기 있는 것 먼저, 학기 미정은 뒤
        {"course_id": ITC_1_1[0], "status": "completed", "taken_year": 1, "taken_semester": 1},
        {"course_id": REQUIRED[0], "status": "completed", "taken_year": None, "taken_semester": None},
    ]
    assert r.json()["items"] == items


def test_put_keeps_given_term_and_planned(client, db):
    signup_and_login(client)
    r = put(client, [{"course_id": ITC_1_1[0], "status": "completed", "taken_year": 2, "taken_semester": 2},
                     {"course_id": ITC_1_2, "status": "planned"}])
    assert r.status_code == 200, r.text
    assert {i["course_id"]: (i["status"], i["taken_year"], i["taken_semester"]) for i in r.json()["items"]} == {
        ITC_1_1[0]: ("completed", 2, 2), ITC_1_2: ("planned", 1, 2)}


def test_put_courses_unknown_400(client, db):
    signup_and_login(client)
    put(client, done(ITC_1_1[0]))
    r = put(client, done(ITC_1_1[1], "nope", ONLY_2025))
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "UNKNOWN_COURSE"
    assert r.json()["error"]["details"]["course_ids"] == [ONLY_2025, "nope"]
    assert [i["course_id"] for i in client.get(C).json()["items"]] == [ITC_1_1[0]]     # 바뀌지 않음


def test_put_duplicate_course_completed_wins(client, db):
    signup_and_login(client)
    r = put(client, [{"course_id": ITC_1_1[0], "status": "planned"}, {"course_id": ITC_1_1[0], "status": "completed"},
                     {"course_id": ITC_1_1[0], "status": "planned"}])
    assert r.status_code == 200, r.text
    assert [(i["course_id"], i["status"]) for i in r.json()["items"]] == [(ITC_1_1[0], "completed")]


def test_put_over_300_400(client, db):
    signup_and_login(client)
    r = put(client, done(*[ITC_1_1[0]] * 301))
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_FAILED"


def test_progress_endpoint_matches_schema(client, db):
    signup_and_login(client)
    put(client, done(*ITC_1_1))
    r = client.get("/api/v1/me/progress")
    assert r.status_code == 200, r.text
    assert schema_required("Progress") <= r.json().keys()
    assert item(r.json(), "major_min")["done"] == 12
    assert item(r.json(), "liberal_min") == {"key": "liberal_min", "label": "교양 학점", "required": 10, "done": 0,
                                             "ok": False}


def test_roadmap_shows_my_status_and_required_courses(client, db):
    signup_and_login(client)
    put(client, done(ITC_1_1[0], REQUIRED[1]))
    rm = client.get("/api/v1/depts/mjc-itc/roadmap", params={"entry_year": 2026}).json()
    status = {c["course_id"]: c["my_status"] for t in rm["terms"] for c in t["courses"]}
    assert status[ITC_1_1[0]] == "completed"
    unscheduled = {c["course_id"]: c["my_status"] for c in rm["unscheduled"]}   # 공통 교양(DATA-05)도 학기 미정
    assert (unscheduled[REQUIRED[0]], unscheduled[REQUIRED[1]]) == (None, "completed")
    assert [cid for cid, st in unscheduled.items() if st] == [REQUIRED[1]]
