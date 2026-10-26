"""명세 Me · Dept · SchoolBrief 응답 만들기. /auth(가입·로그인)와 /me(BE-05)가 같이 쓴다."""

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from server.db.models import Curriculum, Department, School, User

_PROGRAM_ORDER = case({"regular": 0, "advanced": 1, "contract": 2}, value=Department.program, else_=9)


def school_brief(school: School) -> dict:
    return {"school_id": school.school_id, "name": school.name}


def entry_years_by_dept(db: Session, school_id: str) -> dict[str, list[int]]:
    rows = db.execute(
        select(Curriculum.dept_id, Curriculum.entry_year)
        .join(Department, Department.dept_id == Curriculum.dept_id)
        .where(Department.school_id == school_id)
        .order_by(Curriculum.entry_year)
    ).all()
    out: dict[str, list[int]] = {}
    for dept_id, year in rows:
        out.setdefault(dept_id, []).append(year)
    return out


def dept_out(d: Department, entry_years: list[int]) -> dict:
    return {"dept_id": d.dept_id, "name": d.name, "program": d.program, "years": d.years,
            "has_profile": d.profile_code is not None, "entry_years": entry_years}


def list_depts(db: Session, school_id: str) -> list[dict]:
    """세션 학교의 학과 전부 — 일반 · 전공심화 · 계약 순, 이름 순."""
    years = entry_years_by_dept(db, school_id)
    depts = db.scalars(select(Department).where(Department.school_id == school_id)
                       .order_by(_PROGRAM_ORDER, Department.name)).all()
    return [dept_out(d, years.get(d.dept_id, [])) for d in depts]


def school_entry_years(db: Session, school_id: str) -> list[int]:
    return sorted({y for ys in entry_years_by_dept(db, school_id).values() for y in ys})


def dept_entry_years(db: Session, dept_id: str) -> list[int]:
    return list(db.scalars(select(Curriculum.entry_year).where(Curriculum.dept_id == dept_id)
                           .order_by(Curriculum.entry_year)))


def me_of(db: Session, user: User) -> dict:
    school = db.get_one(School, user.school_id)
    dept = db.get_one(Department, user.dept_id)
    return {
        "user_id": user.user_id,
        "email": user.email,
        "school": school_brief(school),
        "dept": dept_out(dept, dept_entry_years(db, dept.dept_id)),
        "entry_year": user.entry_year,
        "cur_year": user.cur_year,
        "cur_semester": user.cur_semester,
        "target_job": None,   # 직무 선택·Job 모양은 BE-05 (/me PATCH · services/jobs)에서 채운다
        "consent_ai": user.consent_ai_at is not None,
        "created_at": user.created_at.isoformat(),
    }
