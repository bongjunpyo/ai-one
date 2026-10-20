"""라우터 공용 의존성. 테스트는 app.dependency_overrides로 바꾼다."""

from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from server.core.settings import settings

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
