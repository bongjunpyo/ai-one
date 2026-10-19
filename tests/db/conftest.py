"""DB 테스트 공통 준비. TEST_DATABASE_URL이 없거나 접속이 안 되면 건너뛴다.

    docker compose run --rm app pytest            # 컨테이너 안 (권장, macOS·Windows 동일)
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[2]
URL = os.environ.get("TEST_DATABASE_URL")


def _alembic(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "server/migrations"))
    cfg.attributes["url"] = url
    return cfg


@pytest.fixture
def engine():
    if not URL:
        pytest.skip("TEST_DATABASE_URL 없음")
    eng = create_engine(URL)
    try:
        with eng.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    except Exception as e:  # 접속 불가
        pytest.skip(f"테스트 DB 접속 불가: {e}")
    command.upgrade(_alembic(URL), "head")
    yield eng
    eng.dispose()


@pytest.fixture
def alembic_cfg():
    return _alembic(URL)
