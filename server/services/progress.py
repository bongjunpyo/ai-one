"""이수 과목 · 졸업요건 진행률 (계획서 BE-09 · 명세 Progress · 제품 원칙 1·2).

판정은 grad_rules.judged의 키만 — 나머지는 advisory(안내). completed_courses는 BE-10(포트폴리오)도 쓴다.
"""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from server.db.models import Course, Curriculum, Department, GradRule, User, UserCourse
from server.services.catalog import curriculum_exact

NO_RULE = {"label": "졸업요건", "note": "입학년도에 맞는 졸업요건이 없어요"}


def select_rule(db: Session, user: User) -> GradRule | None:
    """학교 · 학과 수업연한 · 입학년도 구간이 맞는 규칙. 규칙은 일반 학과 기준이라 전공심화에는 붙이지 않는다(BE-09)."""
    dept = db.get_one(Department, user.dept_id)
    if dept.program != "regular":
        return None
    return db.scalars(select(GradRule).where(
        GradRule.school_id == user.school_id, GradRule.years == dept.years,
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
        return {"rule": {}, "items": [], "advisory": [NO_RULE]}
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
