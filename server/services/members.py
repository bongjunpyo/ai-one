"""관리자 회원 탈퇴 처리 탭 — 회원 목록 · 탈퇴 처리 (C41, BE-13). 명세 AdminUser · listUsers · deleteUser."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import Department, School, StudentVerification, User
from server.services.me import delete_account, school_brief

log = logging.getLogger("server.members")


def _escape_like(q: str) -> str:
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_users(db: Session, q: str | None) -> list[dict]:
    """최근 가입부터. q = 이메일 부분 일치(대소문자 무시, % _는 글자 그대로). 관리자도 나온다(is_admin)."""
    stmt = (select(User, School, Department).join(School, School.school_id == User.school_id)
            .join(Department, Department.dept_id == User.dept_id)
            .order_by(User.created_at.desc(), User.user_id.desc()))
    if q:
        stmt = stmt.where(User.email.ilike(f"%{_escape_like(q)}%", escape="\\"))
    rows = db.execute(stmt).all()
    status = _latest_status(db, [u.user_id for u, _, _ in rows])
    return [{
        "user_id": u.user_id,
        "email": u.email,
        # 명세 AdminUser: 이름 = 승인된 서류의 이름(C34, 승인 전 null) · 상태 = Me.verification.status.
        # 관리자 줄은 둘 다 비운다(null · none) — 학생 계정을 grant한 관리자도 "학생"으로 보이지 않게
        "name": None if u.is_admin else u.name,
        "school": school_brief(s),
        "dept": {"dept_id": d.dept_id, "name": d.name},
        "entry_year": u.entry_year,
        "verification_status": "none" if u.is_admin else status.get(u.user_id, "none"),
        "is_admin": u.is_admin,
        "created_at": u.created_at.isoformat(),
    } for u, s, d in rows]


def _latest_status(db: Session, user_ids: list[int]) -> dict[int, str]:
    """사용자별 가장 최근 제출의 상태 — Me.verification.status와 같은 순서(created_at, verification_id)."""
    if not user_ids:
        return {}
    q = (select(StudentVerification.user_id, StudentVerification.status)
         .where(StudentVerification.user_id.in_(user_ids))
         .order_by(StudentVerification.created_at, StudentVerification.verification_id))
    return {uid: st for uid, st in db.execute(q)}                 # 뒤의 것(최근)이 덮어쓴다


def delete_user(db: Session, user_id: int) -> None:
    """DELETE /me와 같은 삭제. 관리자 계정(자기 자신 포함)은 409. 커밋 · 로그는 호출자."""
    user = db.get(User, user_id, with_for_update=True)
    if user is None:
        raise ApiError(404, "NOT_FOUND", "찾을 수 없습니다.")
    if user.is_admin:
        raise ApiError(409, "CANNOT_DELETE_ADMIN", "관리자 계정은 탈퇴시킬 수 없어요.")
    delete_account(db, user)


def log_deleted(admin_id: int, user_id: int) -> None:
    """번호만 남긴다 — 이메일 · 이름은 로그에 쓰지 않는다 (결정 41)."""
    log.info("관리자 #%s가 회원 #%s 탈퇴 처리", admin_id, user_id)
