"""학생 인증 — 서류 사진(가림) 제출 · 내 상태 · 관리자 승인 (C32~C35, BE-12).

가린 사진만 저장하고 승인·반려 때 지운다. 원본 사진 · OCR 원문은 저장 · 반환 · 로그하지 않는다(C34).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.models import StudentVerification, User


def _iso(dt) -> str | None:
    return dt.isoformat() if dt is not None else None


def latest_of(db: Session, user: User) -> StudentVerification | None:
    q = (select(StudentVerification).where(StudentVerification.user_id == user.user_id)
         .order_by(StudentVerification.created_at.desc(), StudentVerification.verification_id.desc()))
    return db.scalars(q).first()


def my_verification(db: Session, user: User) -> dict:
    """명세 MyVerification — 가장 최근 제출. 없으면 status none."""
    row = latest_of(db, user)
    if row is None:
        return {"status": "none", "doc_type": None, "submitted_at": None, "decided_at": None, "reject_reason": None}
    return {"status": row.status, "doc_type": row.doc_type, "submitted_at": _iso(row.created_at),
            "decided_at": _iso(row.decided_at), "reject_reason": row.reject_reason}
