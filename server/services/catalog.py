"""학과 · 교육과정 조회 (계획서 BE-05 제공 → BE-06 로드맵 · BE-07 자격증이 씀).

모든 조회는 세션 학교 기준 — 다른 학교 학과는 404 (제품 원칙 §6).
"""

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import Curriculum, Department, School, User

_PROGRAM_ORDER = case({"regular": 0, "advanced": 1, "contract": 2}, value=Department.program, else_=9)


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


def dept_entry_years(db: Session, dept_id: str) -> list[int]:
    return list(db.scalars(select(Curriculum.entry_year).where(Curriculum.dept_id == dept_id)
                           .order_by(Curriculum.entry_year)))


def dept_out(d: Department, entry_years: list[int]) -> dict:
    """명세 Dept."""
    return {"dept_id": d.dept_id, "name": d.name, "program": d.program, "years": d.years,
            "has_profile": d.profile_code is not None, "entry_years": entry_years}


def list_depts(db: Session, school_id: str, program: str | None = None) -> list[dict]:
    """세션 학교의 학과 — 일반 · 전공심화 · 계약 순, 가나다 순."""
    years = entry_years_by_dept(db, school_id)
    q = select(Department).where(Department.school_id == school_id)
    if program:
        q = q.where(Department.program == program)
    # DB 기본 정렬 규칙(en_US.utf8)은 한글을 가나다로 세우지 않는다. "C" = 유니코드 순 = 가나다 (영문은 한글 앞)
    q = q.order_by(_PROGRAM_ORDER, Department.name.collate("C"))
    return [dept_out(d, years.get(d.dept_id, [])) for d in db.scalars(q)]


def school_entry_years(db: Session, school_id: str) -> list[int]:
    return sorted({y for ys in entry_years_by_dept(db, school_id).values() for y in ys})


def signup_schools(db: Session) -> list[dict]:
    """가입 폼의 학교 목록(명세 SignupSchool) — 준비된 학교만, 이름순(C32). 로그인 전이라 학과·입학년도를 같이 준다."""
    q = select(School).where(School.status == "ready").order_by(School.name.collate("C"))
    return [{"school_id": s.school_id, "name": s.name, "departments": list_depts(db, s.school_id),
             "entry_years": school_entry_years(db, s.school_id)} for s in db.scalars(q)]


def dept_in_school(db: Session, school_id: str, dept_id: str) -> Department | None:
    d = db.get(Department, dept_id)
    return d if d is not None and d.school_id == school_id else None


def get_dept_or_404(db: Session, user: User, dept_id: str) -> Department:
    d = dept_in_school(db, user.school_id, dept_id)
    if d is None:
        raise ApiError(404, "NOT_FOUND", "찾을 수 없습니다.")
    return d


def curriculum_exact(db: Session, dept_id: str, entry_year: int) -> Curriculum | None:
    return db.scalars(select(Curriculum).where(Curriculum.dept_id == dept_id,
                                               Curriculum.entry_year == entry_year)).first()


def resolve_curriculum(db: Session, dept: Department, entry_year: int | None, user: User | None) -> Curriculum:
    """B5 — 요청 연도(없으면 내 학과일 때 내 입학년도, 아니면 최신) 이하에서 가장 가까운 교육과정. 없으면 400."""
    want = entry_year
    if want is None and user is not None and user.dept_id == dept.dept_id:
        want = user.entry_year
    q = select(Curriculum).where(Curriculum.dept_id == dept.dept_id)
    if want is not None:
        q = q.where(Curriculum.entry_year <= want)
    cur = db.scalars(q.order_by(Curriculum.entry_year.desc())).first()
    if cur is None:
        raise ApiError(400, "INVALID_ENTRY_YEAR", "그 입학년도의 교육과정이 없어요.")
    return cur
