"""인증 로직 (계획서 BE-04 · C14 · C15 · C30 · A1). 오류 코드·상태는 명세 표가 정본.

커밋은 라우터가 아니라 여기서 한다 — 메일 실패(503)일 때 인증번호 행을 남기지 않으려고(C30).
로그에 비밀번호·인증번호·토큰을 남기지 않는다(결정 41).
"""

import math
import re
from datetime import datetime, timedelta
from functools import lru_cache

from fastapi import Response
from sqlalchemy import any_, delete, literal, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.core import mailer, security
from server.core.cookies import set_session_cookies
from server.core.errors import ApiError
from server.core.settings import Settings
from server.db.models import AuthRefreshToken, Department, EmailVerification, School, User
from server.services.catalog import dept_entry_years

CODE_TTL = timedelta(minutes=3)              # C30
RESEND_AFTER = timedelta(seconds=60)
LOCK_AFTER = 5                               # 인증번호·로그인 공통
LOCK_FOR = timedelta(minutes=15)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

VERIFY_INVALID = ("VERIFY_TOKEN_INVALID", "인증이 만료됐어요. 처음부터 다시 해 주세요.")
CREDENTIALS = ("INVALID_CREDENTIALS", "이메일 또는 비밀번호가 맞지 않아요.")
PW_RULE = "비밀번호는 8~64자, 영문·숫자·특수문자(!@#$%^&*)를 하나씩 넣어 주세요. 공백·한글·다른 기호는 쓸 수 없어요."


def _retry_after(until: datetime, now: datetime) -> int:
    return max(1, math.ceil((until - now).total_seconds()))


def too_many(code: str, message: str, until: datetime, now: datetime) -> ApiError:
    sec = _retry_after(until, now)
    return ApiError(429, code, message, details={"retry_after": sec}, headers={"Retry-After": str(sec)})


def mail_unavailable() -> ApiError:
    return ApiError(503, "MAIL_UNAVAILABLE", "지금 메일을 보낼 수 없어요. 잠시 후 다시 시도해 주세요.")


def normalize_email(raw: str) -> str:
    email = raw.strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 255:
        raise ApiError(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", fields={"email": "이메일 형식이 아니에요."})
    return email


def school_for_email(db: Session, email: str) -> School | None:
    domain = email.rsplit("@", 1)[1]
    return db.scalars(select(School).where(literal(domain) == any_(School.email_domains))).first()


def ready_school(db: Session, email: str) -> School:
    school = school_for_email(db, email)
    if school is None:
        raise ApiError(400, "SCHOOL_NOT_SUPPORTED", "학교 이메일만 쓸 수 있어요.")
    if school.status != "ready":
        raise ApiError(403, "SCHOOL_PREPARING", f"{school.name}은 아직 준비 중이에요.")
    return school


def user_by_email(db: Session, email: str, *, lock: bool = False) -> User | None:
    q = select(User).where(User.email == email)
    return db.scalars(q.with_for_update() if lock else q).first()


# ── 인증번호 ─────────────────────────────────────────────

def issue_code(db: Session, email: str, purpose: str, now: datetime, cfg: Settings) -> School:
    """검사 → 행 교체 → 메일 → 커밋. 메일이 실패하면 롤백(인증번호·재발송 타이머 안 남김) 후 503."""
    school = ready_school(db, email)
    if cfg.is_prod and not cfg.smtp_host:
        raise mail_unavailable()                       # 가입 여부를 보기 전에 — 재설정에서 계정 존재가 새지 않게
    exists = user_by_email(db, email) is not None
    if purpose == "signup" and exists:
        raise ApiError(409, "EMAIL_TAKEN", "이미 가입한 이메일이에요.")
    if purpose == "reset_password" and not exists:
        return school                                  # 같은 200 응답, 메일·행 없음 (명세: 계정 존재 노출 방지)

    row = db.get(EmailVerification, (email, purpose), with_for_update=True)
    if row is not None and row.resend_at > now:
        raise too_many("RESEND_TOO_SOON", "잠시 후 다시 받을 수 있어요.", row.resend_at, now)
    if row is not None and row.locked_until is not None and row.locked_until > now:
        raise too_many("CODE_LOCKED", "인증번호를 여러 번 틀렸어요. 잠시 후 다시 시도해 주세요.", row.locked_until, now)

    code = security.new_code()
    if row is None:
        row = EmailVerification(email=email, purpose=purpose)
        db.add(row)
    row.code_hash = security.hash_code(code, cfg=cfg)
    row.expires_at, row.resend_at = now + CODE_TTL, now + RESEND_AFTER
    row.attempts, row.locked_until, row.verified_at = 0, None, None
    db.flush()
    try:
        mailer.send_code(email, code, purpose, cfg=cfg)
    except mailer.MailUnavailable:
        db.rollback()
        raise mail_unavailable() from None
    db.commit()
    return school


def check_code(db: Session, email: str, purpose: str, code: str, now: datetime, cfg: Settings) -> School:
    row = db.get(EmailVerification, (email, purpose), with_for_update=True)
    if row is None:
        raise ApiError(410, "CODE_EXPIRED", "인증번호가 만료됐어요. 다시 받아 주세요.")
    if row.locked_until is not None and row.locked_until > now:
        raise too_many("CODE_LOCKED", "인증번호를 여러 번 틀렸어요. 잠시 후 다시 시도해 주세요.", row.locked_until, now)
    if row.expires_at <= now:
        raise ApiError(410, "CODE_EXPIRED", "인증번호가 만료됐어요. 다시 받아 주세요.")
    if not security.hmac_equal(row.code_hash, security.hash_code(code, cfg=cfg)):
        row.attempts += 1
        left = max(0, LOCK_AFTER - row.attempts)
        if left == 0:
            row.locked_until = now + LOCK_FOR
        db.commit()
        raise ApiError(400, "CODE_INVALID", "인증번호가 맞지 않아요.", details={"attempts_left": left})
    row.verified_at = now
    db.commit()
    return ready_school(db, email)


def consume_verification(db: Session, token: str, purpose: str, now: datetime, cfg: Settings) -> security.VerifyClaims:
    """verify_token 검사 + 확인된 인증번호 행이 있어야 통과. 행은 지워 토큰을 한 번만 쓰게 한다(커밋은 호출자)."""
    try:
        claims = security.decode_verify_token(token, purpose, now=now, cfg=cfg)
    except (security.TokenExpired, security.TokenInvalid):
        raise ApiError(401, *VERIFY_INVALID) from None
    row = db.get(EmailVerification, (claims.email, purpose), with_for_update=True)
    if row is None or row.verified_at is None:
        raise ApiError(401, *VERIFY_INVALID)
    db.delete(row)
    return claims


# ── 가입 · 로그인 · 세션 ─────────────────────────────────

def check_password_rule(pw: str) -> None:
    if not security.is_strong_password(pw):
        raise ApiError(400, "WEAK_PASSWORD", PW_RULE)


def create_user(db: Session, body, now: datetime, cfg: Settings) -> User:
    claims = consume_verification(db, body.verify_token, "signup", now, cfg)
    if body.consent_privacy is not True:
        raise ApiError(400, "CONSENT_REQUIRED", "개인정보 수집·이용에 동의해 주세요.")
    check_password_rule(body.password)
    dept = db.get(Department, body.dept_id)
    if dept is None or dept.school_id != claims.school_id:
        raise ApiError(400, "INVALID_DEPT", "학과를 다시 골라 주세요.")
    if body.entry_year not in dept_entry_years(db, dept.dept_id):
        raise ApiError(400, "INVALID_ENTRY_YEAR", "그 입학년도의 교육과정이 없어요.")
    if body.cur_year is not None and dept.years is not None and body.cur_year > dept.years:
        raise ApiError(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.",
                       fields={"cur_year": f"이 학과는 {dept.years}학년까지예요."})
    if user_by_email(db, claims.email) is not None:
        raise ApiError(409, "EMAIL_TAKEN", "이미 가입한 이메일이에요.")
    user = User(school_id=claims.school_id, dept_id=dept.dept_id, email=claims.email, entry_year=body.entry_year,
                cur_year=body.cur_year, cur_semester=body.cur_semester, consent_privacy_at=now,
                consent_ai_at=now if body.consent_ai else None, password_hash=security.hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:                             # 같은 이메일 동시 가입
        db.rollback()
        raise ApiError(409, "EMAIL_TAKEN", "이미 가입한 이메일이에요.") from None
    return user


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return security.hash_password("dummy-password-1!")


def login(db: Session, email: str, password: str, now: datetime) -> User:
    user = user_by_email(db, email, lock=True)
    if user is None:
        security.verify_password(password, _dummy_hash())   # 없는 이메일도 비슷한 시간이 걸리게
        raise ApiError(401, *CREDENTIALS)
    if user.locked_until is not None and user.locked_until > now:
        raise too_many("LOGIN_LOCKED", "로그인을 여러 번 실패했어요. 잠시 후 다시 시도해 주세요.", user.locked_until, now)
    if not security.verify_password(password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= LOCK_AFTER:
            user.locked_until, user.failed_logins = now + LOCK_FOR, 0
        db.commit()
        raise ApiError(401, *CREDENTIALS)
    user.failed_logins, user.locked_until = 0, None
    return user


def issue_session(db: Session, user: User, response: Response, now: datetime, cfg: Settings) -> None:
    """access 발급 + refresh 행 삽입 + 쿠키 2개. 커밋은 호출자."""
    raw, hashed = security.new_refresh_token()
    db.add(AuthRefreshToken(user_id=user.user_id, token_hash=hashed,
                            expires_at=now + timedelta(seconds=cfg.refresh_ttl_seconds)))
    set_session_cookies(response, security.make_access_token(user.user_id, now, cfg=cfg), raw, cfg)


def rotate_refresh(db: Session, raw: str | None, now: datetime, cfg: Settings) -> User:
    """회전. 폐기된 지 REFRESH_GRACE(30초) 안의 토큰은 한 번 더 받아준다(C15 — 탭 2개 동시 갱신)."""
    invalid = ApiError(401, "REFRESH_INVALID", "다시 로그인해 주세요.")
    if not raw:
        raise invalid
    row = db.scalars(select(AuthRefreshToken).where(AuthRefreshToken.token_hash == security.hash_token(raw))
                     .with_for_update()).first()
    if row is None or row.expires_at <= now:
        raise invalid
    if row.revoked_at is not None:
        if now - row.revoked_at > timedelta(seconds=cfg.refresh_grace_seconds):
            raise invalid
    else:
        row.revoked_at = now
    user = db.get(User, row.user_id)
    if user is None:
        raise invalid
    return user


def revoke_refresh(db: Session, user_id: int, raw: str | None) -> None:
    """로그아웃 — 행을 지운다. revoked_at은 회전 표시로만 써서 30초 유예가 로그아웃 토큰에 걸리지 않게(C15)."""
    if raw:
        db.execute(delete(AuthRefreshToken)
                   .where(AuthRefreshToken.user_id == user_id, AuthRefreshToken.token_hash == security.hash_token(raw)))


def revoke_all(db: Session, user_id: int) -> None:
    """비밀번호 재설정·변경·탈퇴 — 그 사용자의 refresh 전부 삭제(다른 기기 로그아웃)."""
    db.execute(delete(AuthRefreshToken).where(AuthRefreshToken.user_id == user_id))


def reset_password(db: Session, token: str, new_password: str, now: datetime, cfg: Settings) -> None:
    claims = consume_verification(db, token, "reset_password", now, cfg)
    user = user_by_email(db, claims.email, lock=True)
    if user is None:
        raise ApiError(401, *VERIFY_INVALID)
    check_password_rule(new_password)
    user.password_hash = security.hash_password(new_password)
    user.failed_logins, user.locked_until = 0, None
    revoke_all(db, user.user_id)

