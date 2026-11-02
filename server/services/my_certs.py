"""내 자격증 상태 — 목록 · 저장 · 삭제 (계획서 BE-09 · 명세 UserCert · C19).

self_reported는 증빙 확인 기능 전까지 항상 true("자기 기재", 제품 원칙 3).
"""

from datetime import date, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import Certification, ExamRound, User, UserCert
from server.services.certs import cert_or_404
from server.services.rounds import rounds_for_cert, to_range


def cert_brief(c: Certification) -> dict:
    """명세 CertBrief."""
    return {"cert_id": c.cert_id, "name": c.name, "grade": c.grade, "kind": c.kind, "source": c.source}


def round_brief(r: ExamRound, written_passed: bool) -> dict:
    """명세 RoundBrief — 필기 접수가 있고 필기 합격 전이면 필기, 아니면 실기 (C19와 같은 기준)."""
    written = r.written_reg is not None and not (written_passed and r.practical_reg is not None)
    reg, exam = (r.written_reg, r.written_exam) if written else (r.practical_reg, r.practical_exam)
    return {"round_id": r.round_id, "label": r.description or "", "phase": "written" if written else "practical",
            "reg": to_range(reg), "exam": to_range(exam)}


def _out(db: Session, uc: UserCert) -> dict:
    rnd = db.get(ExamRound, uc.target_round_id) if uc.target_round_id is not None else None
    return {
        "cert": cert_brief(db.get_one(Certification, uc.cert_id)),
        "status": uc.status,
        "target_round": round_brief(rnd, uc.status == "written_passed") if rnd is not None else None,
        "acquired_on": uc.acquired_on.isoformat() if uc.acquired_on else None,
        "score": uc.score,
        "score_expires_on": uc.score_expires_on.isoformat() if uc.score_expires_on else None,
        "self_reported": uc.self_reported,
        "updated_at": uc.updated_at.isoformat(),
    }


def list_my_certs(db: Session, user: User) -> list[dict]:
    """최근에 바꾼 것부터."""
    rows = db.scalars(select(UserCert).where(UserCert.user_id == user.user_id)
                      .order_by(UserCert.updated_at.desc(), UserCert.cert_id))
    return [_out(db, uc) for uc in rows]


def put_my_cert(db: Session, user: User, cert_id: str, body: dict, now: datetime, today: date) -> dict:
    """없으면 만들고 있으면 덮어쓴다(보내지 않은 칸은 비운다). 목표 회차는 그 자격증의 회차여야 한다. 커밋은 호출자."""
    cert = cert_or_404(db, cert_id)
    rid = body.get("target_round_id")
    if rid is not None and rid not in {r.round_id for r in rounds_for_cert(db, cert, None, False, today)}:
        raise ApiError(400, "INVALID_ROUND", "그 자격증의 회차가 아니에요.")
    uc = db.get(UserCert, (user.user_id, cert_id)) or UserCert(user_id=user.user_id, cert_id=cert_id)
    uc.status, uc.target_round_id = body["status"], rid
    uc.acquired_on, uc.score, uc.score_expires_on = body.get("acquired_on"), body.get("score"), body.get("score_expires_on")
    uc.self_reported, uc.updated_at = True, now
    db.add(uc)
    db.flush()
    return _out(db, uc)


def delete_my_cert(db: Session, user: User, cert_id: str) -> None:
    """내 기록이 없으면 404 (남의 것도 같다). 커밋은 호출자."""
    gone = db.execute(delete(UserCert).where(UserCert.user_id == user.user_id, UserCert.cert_id == cert_id))
    if gone.rowcount == 0:
        raise ApiError(404, "NOT_FOUND", "찾을 수 없습니다.")
