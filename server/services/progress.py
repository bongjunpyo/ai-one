"""이수 과목 · 졸업요건 진행률 (계획서 BE-09 · 명세 Progress · 제품 원칙 1·2).

판정은 grad_rules.judged의 키만 — 나머지는 advisory(안내). completed_courses는 BE-10(포트폴리오)도 쓴다.
"""

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import Course, Curriculum, Department, GradRule, User, UserCourse
from server.services.catalog import curriculum_exact, dept_top_years, grade_count

# 규칙이 없을 때 안내 — 전공심화는 입학년도가 아니라 과정에 규칙 자료가 없다 (리뷰 11-02)
NO_RULE_NOTE = {"regular": "입학년도에 맞는 졸업요건이 없어요", "advanced": "전공심화 과정의 졸업요건 자료가 아직 없어요"}


def _course_out(uc: UserCourse) -> dict:
    return {"course_id": uc.course_id, "status": uc.status, "taken_year": uc.taken_year,
            "taken_semester": uc.taken_semester}


def list_courses(db: Session, user: User) -> list[dict]:
    """명세 UserCourse 목록 — 이수 학기 순, 학기 미정은 뒤. 지금 교육과정에 없는 옛 과목도 그대로 돌려준다
    (화면이 UNKNOWN_COURSE를 보고 빼고 다시 저장한다, #71)."""
    rows = db.scalars(select(UserCourse).where(UserCourse.user_id == user.user_id).order_by(
        UserCourse.taken_year.asc().nulls_last(), UserCourse.taken_semester.asc().nulls_last(), UserCourse.course_id))
    return [_course_out(uc) for uc in rows]


def replace_courses(db: Session, user: User, items: list[dict]) -> list[dict]:
    """PUT /me/courses — 내 교육과정 과목만, 통째로 교체. 같은 과목이 여럿이면 completed가 이긴다(목과 같음).
    이수 학기를 비워 보내면 과목의 학년 · 학기. 커밋은 호출자."""
    cur = curriculum_exact(db, user.dept_id, user.entry_year)
    courses = ({c.course_id: c for c in db.scalars(select(Course).where(Course.curriculum_id == cur.curriculum_id))}
               if cur is not None else {})
    unknown = sorted({i["course_id"] for i in items} - courses.keys())
    if unknown:
        raise ApiError(400, "UNKNOWN_COURSE", "교과과정에 없는 과목이 있어요.", details={"course_ids": unknown})
    merged: dict[str, dict] = {}
    for i in items:
        prev = merged.get(i["course_id"])
        if prev is None or (prev["status"] != "completed" and i["status"] == "completed"):
            merged[i["course_id"]] = i
    db.execute(delete(UserCourse).where(UserCourse.user_id == user.user_id))
    for cid, i in merged.items():
        c = courses[cid]
        given = i.get("taken_year") is not None or i.get("taken_semester") is not None
        db.add(UserCourse(user_id=user.user_id, course_id=cid, status=i["status"],
                          taken_year=i.get("taken_year") if given else c.year,
                          taken_semester=i.get("taken_semester") if given else c.semester))
    db.flush()
    return list_courses(db, user)


def select_rule(db: Session, user: User) -> GradRule | None:
    """학교 · 과정(일반 · 전공심화) · 그 입학년도 교육과정의 학년 수(C31) · 입학년도 구간이 맞는 규칙.
    학과의 최신 수업연한으로 고르면 드론정보 2024(3년제 교육과정)에 2년제 규칙이 붙는다 (11-02)."""
    dept = db.get_one(Department, user.dept_id)
    years = grade_count(dept.years, dept_top_years(db, dept.dept_id).get(user.entry_year))
    return db.scalars(select(GradRule).where(
        GradRule.school_id == user.school_id, GradRule.program == dept.program, GradRule.years == years,
        GradRule.entry_year_from <= user.entry_year,
        or_(GradRule.entry_year_to.is_(None), GradRule.entry_year_to >= user.entry_year),
    ).order_by(GradRule.entry_year_from.desc())).first()


def completed_courses(db: Session, user: User) -> list[tuple[Course, UserCourse]]:
    """내 이수(completed) 기록 중 지금 내 교육과정(학과 · 입학년도)에 있는 과목만."""
    cur: Curriculum | None = curriculum_exact(db, user.dept_id, user.entry_year)
    if cur is None:
        return []
    rows = db.execute(select(Course, UserCourse)
                      .join(UserCourse, UserCourse.course_id == Course.course_id)
                      .where(Course.curriculum_id == cur.curriculum_id, UserCourse.user_id == user.user_id,
                             UserCourse.status == "completed")
                      .order_by(Course.course_id)).all()
    return [(c, uc) for c, uc in rows]


def _measure(rule: GradRule, key: str, done: list[tuple[Course, UserCourse]]) -> tuple[str, int] | None:
    """판정 키 → (이름, 이수한 양). 모르는 키는 None."""
    if key == "major_min":
        return "전공 학점", sum(c.credits or 0 for c, _ in done if c.category == "전공")
    if key == "liberal_min":                    # C42 — 지정 교양필수 · 공통 교양 · 학과 교양 모두 (DATA-05)
        return "교양 학점", sum(c.credits or 0 for c, _ in done if c.category == "교양")
    if key == "liberal_required_min":
        names = [r["name"] for r in rule.required_courses]
        return f"지정 교양필수 ({' · '.join(names)})", sum(c.credits or 0 for c, _ in done if c.name in names)
    if key == "min_semesters":
        terms = {(uc.taken_year, uc.taken_semester) for _, uc in done
                 if uc.taken_year is not None and uc.taken_semester is not None}
        return "이수 학기", len(terms)
    return None


def grad_progress(db: Session, user: User) -> dict:
    """명세 Progress."""
    rule = select_rule(db, user)
    if rule is None:
        program = db.get_one(Department, user.dept_id).program
        note = NO_RULE_NOTE.get(program, "이 과정의 졸업요건 자료가 아직 없어요")
        return {"rule": {}, "items": [], "advisory": [{"label": "졸업요건", "note": note}]}
    done = completed_courses(db, user)
    items, advisory = [], []
    for key in rule.judged:
        required, measured = getattr(rule, key, None), _measure(rule, key, done)
        if required is None or measured is None:
            advisory.append({"label": key, "note": "아직 계산하지 않는 항목이에요"})
            continue
        label, value = measured
        items.append({"key": key, "label": label, "required": required, "done": value, "ok": value >= required})
    return {
        "rule": {"years": rule.years, "entry_year_from": rule.entry_year_from, "source": rule.source,
                 "checked_at": rule.checked_at.isoformat()},
        "items": items,
        "advisory": advisory + list(rule.advisory),
    }
