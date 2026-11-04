"""명세 Me · SchoolBrief 응답. /auth(가입·로그인)와 /me가 같이 쓴다."""

from datetime import datetime

from sqlalchemy import delete
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import Department, EmailVerification, School, User
from server.services.catalog import curriculum_exact, dept_in_school, dept_out, dept_top_years, grade_count
from server.services.jobs import find_job
from server.services.verification import my_verification


def school_brief(school: School) -> dict:
    return {"school_id": school.school_id, "name": school.name}


def target_job_of(db: Session, user: User) -> dict | None:
    """저장된 job_key → 내 교육과정(학과 · 입학년도)의 Job. 목록에 없으면 null."""
    cur = curriculum_exact(db, user.dept_id, user.entry_year)
    return find_job(db, cur, user.target_job) if cur is not None else None


def me_of(db: Session, user: User) -> dict:
    school = db.get_one(School, user.school_id)
    dept = db.get_one(Department, user.dept_id)
    return {
        "user_id": user.user_id,
        "email": user.email,
        "name": user.name,                                  # 승인된 서류의 이름 (C34) — 승인 전 null
        "school": school_brief(school),
        "verification": my_verification(db, user),
        "is_admin": user.is_admin,                          # 관리자면 학생 인증 없이 다 쓴다 (C41)
        "dept": dept_out(dept, dept_top_years(db, dept.dept_id)),
        "entry_year": user.entry_year,
        "cur_year": user.cur_year,
        "cur_semester": user.cur_semester,
        "target_job": target_job_of(db, user),
        "consent_ai": user.consent_ai_at is not None,
        "created_at": user.created_at.isoformat(),
    }


def delete_account(db: Session, user: User) -> None:
    """탈퇴 — 본인(DELETE /me)과 관리자 처리(DELETE /admin/users/{id})가 같이 쓴다 (결정 41, C41). 커밋은 호출자.
    사용자 표(이수 · 일정 · 자격증 · 학생 인증 …) + refresh 토큰은 ON DELETE CASCADE. 인증번호는 FK가 없어 이메일로 지운다."""
    db.execute(delete(EmailVerification).where(EmailVerification.email == user.email))
    db.delete(user)


def update_me(db: Session, user: User, patch: dict, now: datetime) -> None:
    """PATCH /me — 보낸 필드만 (계획서 BE-05 · 명세 updateMe). 커밋은 호출자."""
    def invalid(field: str, msg: str) -> ApiError:
        return ApiError(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", fields={field: msg})

    if not patch:
        raise invalid("body", "바꿀 항목을 하나 이상 보내 주세요.")
    for f in ("dept_id", "entry_year", "consent_ai"):
        if f in patch and patch[f] is None:
            raise invalid(f, "비울 수 없어요.")

    dept = db.get_one(Department, user.dept_id)
    if "dept_id" in patch:
        new = dept_in_school(db, user.school_id, patch["dept_id"])
        if new is None:
            raise ApiError(400, "INVALID_DEPT", "학과를 다시 골라 주세요.")
        dept = new
    entry_year = patch.get("entry_year", user.entry_year)
    cur = curriculum_exact(db, dept.dept_id, entry_year)
    if cur is None:
        raise ApiError(400, "INVALID_ENTRY_YEAR", "그 입학년도의 교육과정이 없어요.")
    cur_year = patch["cur_year"] if "cur_year" in patch else user.cur_year
    grades = grade_count(dept.years, dept_top_years(db, dept.dept_id)[entry_year])   # C31 — 바꾼 뒤 기준
    if cur_year is not None and cur_year > grades:
        raise invalid("cur_year", f"이 학과는 {grades}학년까지예요.")

    changed_curriculum = (dept.dept_id, entry_year) != (user.dept_id, user.entry_year)
    if "target_job" in patch:
        if patch["target_job"] is None:
            user.target_job = None
        else:
            job = find_job(db, cur, patch["target_job"])
            if job is None:
                raise ApiError(400, "INVALID_JOB", "이 학과에 없는 직무예요.")
            user.target_job = job["job_key"]
    elif changed_curriculum and user.target_job and find_job(db, cur, user.target_job) is None:
        user.target_job = None                       # 학과를 바꾸면 새 목록에 없는 직무는 비운다 (명세)

    user.dept_id, user.entry_year, user.cur_year = dept.dept_id, entry_year, cur_year
    if "cur_semester" in patch:
        user.cur_semester = patch["cur_semester"]
    if "consent_ai" in patch:
        if not patch["consent_ai"]:
            user.consent_ai_at = None
        elif user.consent_ai_at is None:              # 이미 동의했으면 처음 동의 시각 유지
            user.consent_ai_at = now
