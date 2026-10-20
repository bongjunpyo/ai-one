"""API 테스트 공통 준비.

- app · client: DB 없이도 뜬다. get_db는 TEST_DATABASE_URL로 바꿔 두어 개발 DB를 건드리지 않는다
  (없으면 접속 불가 주소 → DB가 필요한 테스트만 실패 대신 건너뛴다).
- seeded: 테스트 DB를 비우고 alembic head + pipeline.load 1회 (세션당 한 번).
- db: seeded 위의 세션. 테스트가 끝나면 사용자 데이터를 비운다.

    docker compose run --rm app pytest tests/api -q
"""

import os
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from server.core.deps import get_db, today_dep
from server.core.settings import Settings
from server.main import create_app
from tests.api.dbutil import UNREACHABLE, override_db, session_factory

ROOT = Path(__file__).resolve().parents[2]
URL = os.environ.get("TEST_DATABASE_URL")
TODAY = date(2026, 10, 18)          # 계획서 §4 테스트 기준일
# 사용자 표는 users에서 CASCADE로 따라 지워진다. email_verifications는 users와 FK가 없어 따로 비운다
USER_TABLES = ("users", "email_verifications")


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(app_env="test", database_url=URL or UNREACHABLE, jwt_secret="test",
                    cookie_secure=False, smtp_host="")


@pytest.fixture
def app(test_settings):
    a = create_app(test_settings)
    a.dependency_overrides[get_db] = override_db(session_factory(test_settings.database_url))
    a.dependency_overrides[today_dep] = lambda: TODAY
    return a


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as c:      # 쿠키는 클라이언트에 유지된다
        yield c


@pytest.fixture(scope="session")
def seeded():
    if not URL:
        pytest.skip("TEST_DATABASE_URL 없음")
    eng = create_engine(URL)
    try:
        with eng.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    except Exception as e:
        pytest.skip(f"테스트 DB 접속 불가: {e}")
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "server/migrations"))
    cfg.attributes["url"] = URL
    command.upgrade(cfg, "head")
    from pipeline.load import load_all
    load_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db(seeded) -> Iterator[Session]:
    s = sessionmaker(bind=seeded, expire_on_commit=False)()
    try:
        yield s
    finally:
        s.close()
        with seeded.begin() as c:
            c.execute(text(f"TRUNCATE {', '.join(USER_TABLES)} RESTART IDENTITY CASCADE"))
