"""BE-09 이수 과목 · 졸업요건 진행률 — 계획서 BE-09 테스트 표 + 결정 13(지정 교양필수 학기 미정 과목).
졸업요건은 data/schools/mjc.json — 2026 입학 3년제: 전공 66 · 지정 교양필수 3(인성채플 1 + 성경과삶 2) · 이수 학기 6.
mjc-itc 2026 교과과정의 1-1 전공 과목은 모두 3학점.
"""
from sqlalchemy import select

from server.db.models import Course, Curriculum, User, UserCourse
from server.services.progress import grad_progress
from tests.api.conftest import signup_and_login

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
    assert p["rule"] == {"years": 3, "entry_year_from": 2026, "source": "해커톤 DESIGN.md §5 / design-2 2.4",
                         "checked_at": "2026-10-05"}
    assert [i["key"] for i in p["items"]] == ["major_min", "liberal_required_min", "min_semesters"]
    assert {"label": "총 졸업학점", "note": "110학점. 교양선택·일반선택이 데이터에 없어 판정하지 않음"} in p["advisory"]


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


def test_progress_without_rule_advisory(client, db):
    u = user_of(db, signup_and_login(client, entry_year=2025))
    p = grad_progress(db, u)
    assert p == {"rule": {}, "items": [],
                 "advisory": [{"label": "졸업요건", "note": "입학년도에 맞는 졸업요건이 없어요"}]}


def test_progress_advanced_has_no_rule(client, db):
    """전공심화 2년제에 일반 2년제 규칙(전공 45)이 붙지 않는다."""
    u = user_of(db, signup_and_login(client, dept_id="mjc-adv-beauty"))
    assert grad_progress(db, u)["items"] == []


def test_progress_ignores_other_curriculum(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, [ONLY_2025])
    p = grad_progress(db, u)
    assert item(p, "major_min")["done"] == 0
    assert item(p, "min_semesters")["done"] == 0
