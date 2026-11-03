"""라우터 공용 의존성. 테스트는 app.dependency_overrides로 바꾼다."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta, timezone
from functools import lru_cache

from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from server.core import security
from server.core.cookies import ACCESS_COOKIE
from server.core.errors import ApiError
from server.core.settings import Settings, settings
from server.db.models import User

KST = timezone(timedelta(hours=9))   # 한국은 서머타임이 없어 고정 오프셋으로 충분 (서버 시계는 UTC)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL 없음")
    return create_engine(settings.database_url, pool_pre_ping=True)


@lru_cache(maxsize=1)
def _sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = _sessionmaker()()
    try:
        yield db
    finally:
        db.close()


def today_dep() -> date:
    """오늘(한국 날짜). 회차 상태·D-day 계산은 이 값을 쓴다 — 테스트는 2026-10-18로 고정."""
    return datetime.now(KST).date()


def now_dep() -> datetime:
    """지금(UTC). 인증번호·토큰 만료는 이 값으로 — 테스트가 시계를 옮긴다."""
    return datetime.now(UTC)


def get_settings(request: Request) -> Settings:
    """create_app(s)에 넘긴 설정. 테스트 앱은 test_settings를 쓴다."""
    return request.app.state.settings


def unauthenticated() -> ApiError:
    return ApiError(401, "UNAUTHENTICATED", "로그인이 필요해요.")


def current_user(request: Request, db: Session = Depends(get_db), now: datetime = Depends(now_dep),
                 cfg: Settings = Depends(get_settings)) -> User:
    """access_token 쿠키 → User. 없음·위조·사용자 없음 → 401 UNAUTHENTICATED, 만료 → 401 TOKEN_EXPIRED."""
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise unauthenticated()
    try:
        user_id = security.decode_access_token(token, now=now, cfg=cfg)
    except security.TokenExpired:
        raise ApiError(401, "TOKEN_EXPIRED", "로그인이 만료됐어요.") from None
    except security.TokenInvalid:
        raise unauthenticated() from None
    user = db.get(User, user_id)
    if user is None:
        raise unauthenticated()
    return user


def optional_user(request: Request, db: Session = Depends(get_db), now: datetime = Depends(now_dep),
                  cfg: Settings = Depends(get_settings)) -> User | None:
    """로그인이 선택인 경로(C24 공통 자료 — /certs*). 쿠키 없음 · 만료 · 위조 · 사용자 없음 → None(비로그인, jp 10-27).
    access 쿠키는 토큰 수명과 같이 사라져 서버는 '만료'와 '비로그인'을 구분하지 못한다."""
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        return None
    try:
        user_id = security.decode_access_token(token, now=now, cfg=cfg)
    except (security.TokenExpired, security.TokenInvalid):
        return None
    return db.get(User, user_id)


def can_use_school_data(user: User) -> bool:
    """학생 인증 승인(users.verified_at — 승인 때 기록, C35)이거나 관리자 (C40)."""
    return user.is_admin or user.verified_at is not None


def approved_user(user: User = Depends(current_user)) -> User:
    """학교 자료 · 내 자료 경로(C40). 승인 전이면 403 VERIFICATION_REQUIRED — 화면은 서류 인증으로 보낸다."""
    if not can_use_school_data(user):
        raise ApiError(403, "VERIFICATION_REQUIRED", "학생 인증이 승인된 뒤에 쓸 수 있어요.")
    return user


def optional_approved_user(user: User | None = Depends(optional_user)) -> User | None:
    """공개 경로(/certs*)용 — 승인 전 사용자는 로그인 전과 같이 None(학교 자료 없음, C40)."""
    return user if user is not None and can_use_school_data(user) else None


def admin_user(user: User = Depends(current_user)) -> User:
    """관리자 경로(C35). 관리자 지정은 Pi 명령어 `python -m server.admin grant <email>`."""
    if not user.is_admin:
        raise ApiError(403, "FORBIDDEN", "관리자만 쓸 수 있어요.")
    return user
