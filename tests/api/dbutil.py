"""API 테스트용 DB 세션 도우미 (conftest와 테스트가 같이 쓴다)."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

UNREACHABLE = "postgresql+psycopg://nobody:nobody@127.0.0.1:1/none"   # 접속 불가 주소 — DB 장애 흉내


def session_factory(url: str) -> sessionmaker[Session]:
    return sessionmaker(bind=create_engine(url, pool_pre_ping=True), expire_on_commit=False)


def override_db(factory: sessionmaker[Session]):
    def _get_db() -> Iterator[Session]:
        s = factory()
        try:
            yield s
        finally:
            s.close()
    return _get_db
