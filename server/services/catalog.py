"""학과 · 교육과정 조회 (계획서 BE-05 제공 → BE-06 로드맵 · BE-07 자격증이 씀).

모든 조회는 세션 학교 기준 — 다른 학교 학과는 404 (제품 원칙 §6).
"""

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import Course, Curriculum, Department, School, User

_PROGRAM_ORDER = case({"regular": 0, "advanced": 1, "contract": 2}, value=Department.program, else_=9)


def grade_count(dept_years: int | None, top_course_year: int | None) -> int:
    """그 교육과정의 학년 수 = max(수업연한, 교육과정 과목의 최대 학년) (C31).
    "지금 학년" 상한(가입 · PATCH /me) · 로드맵 학기 범위 · 명세 Dept.years_by_entry_year가 모두 이 값."""
    return max(dept_years or 0, top_course_year or 0) or 1


def _top_course_years(db: Session, *where) -> dict[str, dict[int, int | None]]:
    """학과 → {입학년도: 그 교육과정 과목의 최대 학년} — 입학년도 오름차순, 학년 없는 과목뿐이면 None."""
    rows = db.execute(
        select(Curriculum.dept_id, Curriculum.entry_year, func.max(Course.year))
        .join(Department, Department.dept_id == Curriculum.dept_id)
        .outerjoin(Course, Course.curriculum_id == Curriculum.curriculum_id)
        .where(*where)
        .group_by(Curriculum.dept_id, Curriculum.entry_year)
        .order_by(Curriculum.entry_year)
    ).all()
    out: dict[str, dict[int, int | None]] = {}
    for dept_id, year, top in rows:
        out.setdefault(dept_id, {})[year] = top
    return out


def top_years_by_dept(db: Session, school_id: str) -> dict[str, dict[int, int | None]]:
    return _top_course_years(db, Department.school_id == school_id)


def dept_top_years(db: Session, dept_id: str) -> dict[int, int | None]:
    return _top_course_years(db, Curriculum.dept_id == dept_id).get(dept_id, {})


def dept_out(d: Department, top_years: dict[int, int | None]) -> dict:
    """명세 Dept. top_years = dept_top_years / top_years_by_dept의 그 학과 값."""
    return {"dept_id": d.dept_id, "name": d.name, "program": d.program, "years": d.years,
            "has_profile": d.profile_code is not None, "entry_years": list(top_years),
            "years_by_entry_year": {str(y): grade_count(d.years, top) for y, top in top_years.items()}}


def list_depts(db: Session, school_id: str, program: str | None = None) -> list[dict]:
    """세션 학교의 학과 — 일반 · 전공심화 · 계약 순, 가나다 순."""
    tops = top_years_by_dept(db, school_id)
    q = select(Department).where(Department.school_id == school_id)
    if program:
        q = q.where(Department.program == program)
    # DB 기본 정렬 규칙(en_US.utf8)은 한글을 가나다로 세우지 않는다. "C" = 유니코드 순 = 가나다 (영문은 한글 앞)
    q = q.order_by(_PROGRAM_ORDER, Department.name.collate("C"))
    return [dept_out(d, tops.get(d.dept_id, {})) for d in db.scalars(q)]


def school_entry_years(db: Session, school_id: str) -> list[int]:
    return sorted({y for ys in top_years_by_dept(db, school_id).values() for y in ys})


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
