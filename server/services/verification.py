"""학생 인증 — 서류 사진(가림) 제출 · 내 상태 · 관리자 승인 (C32~C35, BE-12).

가린 사진만 저장하고 승인·반려 때 지운다. 원본 사진 · OCR 원문은 저장 · 반환 · 로그하지 않는다(C34).
"""

import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.core import mailer
from server.core.errors import ApiError
from server.core.settings import Settings
from server.db.models import School, StudentVerification, User
from server.services import doc_ocr
from server.services.auth import too_many

log = logging.getLogger("server.verification")

MAX_BYTES = 10 * 1024 * 1024
DAILY_LIMIT = 5                                   # 첫 시도부터 24시간, 실패 포함 (파일 형식 · 크기 거절은 안 셈)
WINDOW = timedelta(hours=24)
DOC_LABEL = {"student_card": "학생증", "enrollment_cert": "재학증명서", "admission_letter": "합격증"}
EXISTS = ("VERIFICATION_EXISTS", "이미 인증 대기 중이거나 인증을 마쳤어요.")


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


def too_large() -> ApiError:
    return ApiError(413, "FILE_TOO_LARGE", "10MB 이하 사진으로 올려 주세요.")


def _count_attempt(user: User, now: datetime) -> None:
    """하루 5회 — 창(첫 시도 + 24시간)이 지났으면 새로 센다. 넘으면 429 (이 요청은 세지 않음)."""
    if user.verify_attempts_since is None or now >= user.verify_attempts_since + WINDOW:
        user.verify_attempts, user.verify_attempts_since = 0, now
    if user.verify_attempts >= DAILY_LIMIT:
        raise too_many("VERIFY_LIMIT", "오늘은 더 낼 수 없어요. 내일 다시 시도해 주세요.",
                       user.verify_attempts_since + WINDOW, now)
    user.verify_attempts += 1


def submit(db: Session, user: User, doc_type: str, name: str, data: bytes, now: datetime, cfg: Settings) -> dict:
    """서류 제출. 시도는 OCR 전에 커밋해 실패도 센다. 실패하면 서류는 아무것도 남기지 않는다."""
    # 잠그면서 다시 읽는다(populate_existing) — 로그인 확인 때 읽은 행은 낡았을 수 있다(병렬 요청으로 한도 우회 금지)
    me = db.scalars(select(User).where(User.user_id == user.user_id).with_for_update()
                    .execution_options(populate_existing=True)).one()
    latest = latest_of(db, me)
    if me.verified_at is not None or (latest is not None and latest.status in ("pending", "approved")):
        raise ApiError(409, *EXISTS)
    try:
        doc_ocr.read_image(data)                           # 형식만 먼저 — FILE_TYPE은 시도로 안 센다
    except doc_ocr.DocError as e:
        raise ApiError(400, e.code, e.message) from None
    _count_attempt(me, now)
    db.commit()                                            # 잠금도 여기서 풀린다 — OCR(수 초) 동안 잡지 않는다

    school = db.get_one(School, me.school_id)
    try:
        result = doc_ocr.process(data, doc_type, school.name, name,
                                 ocr=doc_ocr.run_ocr, faces=doc_ocr.find_faces)
    except doc_ocr.DocError as e:
        raise ApiError(400, e.code, e.message) from None
    row = StudentVerification(user_id=me.user_id, school_id=me.school_id, doc_type=doc_type, claimed_name=name,
                              school_match=result.school_match, name_match=result.name_match,
                              masked_image=result.masked_jpeg, created_at=now)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:                                 # 두 번 누르기 — 사용자당 대기 1건 (uq_verification_pending)
        db.rollback()
        raise ApiError(409, *EXISTS) from None
    _notify_admin(row, school, cfg)
    return my_verification(db, me)


def _notify_admin(row: StudentVerification, school: School, cfg: Settings) -> None:
    """관리자 알림 — 번호 · 학교 · 서류 종류만(이름 · 이메일 없음). 실패해도 제출은 성공."""
    if not cfg.admin_notify_email:
        return
    body = (f"새 학생 인증 요청이 들어왔어요.\n\n번호 #{row.verification_id}\n학교 {school.name}\n"
            f"서류 {DOC_LABEL[row.doc_type]}\n\n관리자 화면이나 Pi의 `python -m server.admin list`로 확인해 주세요.\n")
    try:
        mailer.send_notice(cfg.admin_notify_email, f"[fde] 새 학생 인증 요청 #{row.verification_id}", body, cfg=cfg)
    except mailer.MailUnavailable:
        log.warning("관리자 알림 메일 실패 #%s", row.verification_id)


# ── 관리자 (C35) ─────────────────────────────────────────

RESULT_SUBJECT = "[fde] 학교 인증 결과"


def not_found() -> ApiError:
    return ApiError(404, "NOT_FOUND", "찾을 수 없습니다.")


def admin_out(db: Session, row: StudentVerification) -> dict:
    """명세 AdminVerification."""
    user, school = db.get_one(User, row.user_id), db.get_one(School, row.school_id)
    return {"verification_id": row.verification_id, "user_id": row.user_id, "email": user.email,
            "school": {"school_id": school.school_id, "name": school.name}, "doc_type": row.doc_type,
            "claimed_name": row.claimed_name, "school_match": row.school_match, "name_match": row.name_match,
            "status": row.status, "reject_reason": row.reject_reason, "created_at": _iso(row.created_at),
            "decided_at": _iso(row.decided_at), "has_image": row.masked_image is not None}


def list_for_admin(db: Session, status: str = "pending") -> list[dict]:
    q = (select(StudentVerification).where(StudentVerification.status == status)
         .order_by(StudentVerification.created_at, StudentVerification.verification_id))
    return [admin_out(db, r) for r in db.scalars(q)]


def masked_image_of(db: Session, verification_id: int) -> bytes:
    row = db.get(StudentVerification, verification_id)
    if row is None or row.masked_image is None:
        raise not_found()
    return row.masked_image


def _decide(db: Session, verification_id: int, admin_id: int | None, now: datetime) -> StudentVerification:
    row = db.get(StudentVerification, verification_id, with_for_update=True)
    if row is None:
        raise not_found()
    if row.status != "pending":
        raise ApiError(409, "ALREADY_DECIDED", "이미 처리한 요청이에요.")
    row.masked_image, row.decided_at, row.decided_by = None, now, admin_id      # 가린 사진도 지운다 (C34)
    return row


def _notify_user(db: Session, row: StudentVerification, body: str, cfg: Settings) -> None:
    try:
        mailer.send_notice(db.get_one(User, row.user_id).email, RESULT_SUBJECT, body, cfg=cfg)
    except mailer.MailUnavailable:
        log.warning("인증 결과 메일 실패 #%s", row.verification_id)


def approve(db: Session, verification_id: int, admin_id: int | None, now: datetime, cfg: Settings) -> dict:
    row = _decide(db, verification_id, admin_id, now)
    row.status = "approved"
    user = db.get_one(User, row.user_id)
    user.name, user.verified_at = row.claimed_name, now
    db.commit()
    _notify_user(db, row, "학교 인증이 완료됐어요.\n", cfg)
    return admin_out(db, row)


def reject(db: Session, verification_id: int, admin_id: int | None, reason: str, now: datetime,
           cfg: Settings) -> dict:
    row = _decide(db, verification_id, admin_id, now)
    row.status, row.reject_reason = "rejected", reason
    db.commit()
    _notify_user(db, row, f"학교 인증이 반려됐어요.\n사유: {reason}\n\n서비스에서 다시 낼 수 있어요.\n", cfg)
    return admin_out(db, row)
