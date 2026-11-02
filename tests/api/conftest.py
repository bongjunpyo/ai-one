"""API 테스트 공통 준비.

- app · client: DB 없이도 뜬다. get_db는 TEST_DATABASE_URL로 바꿔 두어 개발 DB를 건드리지 않는다
  (없으면 접속 불가 주소 → DB가 필요한 테스트만 실패 대신 건너뛴다).
- seeded: 테스트 DB를 비우고 alembic head + pipeline.load 1회 (세션당 한 번).
- db: seeded 위의 세션. 테스트가 끝나면 사용자 데이터를 비운다.

    docker compose run --rm app pytest tests/api -q
"""

import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import yaml
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from server.core import mailer
from server.core.deps import get_db, now_dep, today_dep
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
    return Settings(app_env="test", database_url=URL or UNREACHABLE, jwt_secret="test-" + "x" * 32,
                    cookie_secure=False, smtp_host="")


class Clock:
    """테스트 시계. clock.advance(minutes=4)로 인증번호·토큰 만료를 바로 본다."""

    def __init__(self) -> None:
        self.now = datetime.now(UTC)

    def advance(self, **kw) -> None:
        self.now += timedelta(**kw)


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def app(test_settings, clock):
    a = create_app(test_settings)
    factory = session_factory(test_settings.database_url)
    a.dependency_overrides[get_db] = override_db(factory)
    a.dependency_overrides[today_dep] = lambda: TODAY
    a.dependency_overrides[now_dep] = lambda: clock.now
    yield a
    factory.kw["bind"].dispose()        # 테스트마다 엔진을 닫는다 — 안 닫으면 연결이 쌓여 DB 한도(100)를 넘는다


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


def last_code(email: str) -> str:
    """SMTP 없는 테스트 메일러(outbox)에서 그 주소로 마지막에 보낸 인증번호. 알림 메일(code 없음)은 건너뛴다."""
    return next(m["code"] for m in reversed(mailer.outbox) if m["to"] == email.strip().lower() and "code" in m)


def approve(client: TestClient, email: str) -> None:
    """학생 인증 승인 상태로 — 관리자 승인이 남기는 users.verified_at만 (C40의 판단 기준, C35).
    서류 제출 · 승인 흐름 자체는 test_verification · test_admin이 본다."""
    gen = client.app.dependency_overrides[get_db]()
    s = next(gen)
    try:
        s.execute(text("UPDATE users SET verified_at = now() WHERE email = :e"), {"e": email.strip().lower()})
        s.commit()
    finally:
        gen.close()


def signup_and_login(client: TestClient, email: str = "t1@mjc.ac.kr", dept_id: str = "mjc-itc",
                     entry_year: int = 2026, password: str = "abcd1234!", school_id: str = "mjc",
                     approved: bool = True) -> dict:
    """가입 3단계 → 로그인된 client(쿠키 유지). 반환은 가입 응답 Me. 이후 API 테스트 공용 (계획서 BE-04 제공).
    approved=True(기본)면 학생 인증 승인까지 — 승인 전에는 학교 자료 · 내 자료가 막힌다(C40).
    승인 전 사용자 · 서류 제출을 보는 테스트는 approved=False."""
    r = client.post("/api/v1/auth/email/code", json={"email": email, "purpose": "signup"})
    assert r.status_code == 200, r.text
    r = client.post("/api/v1/auth/email/verify", json={"email": email, "purpose": "signup", "code": last_code(email)})
    assert r.status_code == 200, r.text
    r = client.post("/api/v1/auth/signup", json={"verify_token": r.json()["verify_token"], "password": password,
                                                 "school_id": school_id, "dept_id": dept_id, "entry_year": entry_year,
                                                 "consent_privacy": True})
    assert r.status_code == 201, r.text
    if approved:
        approve(client, email)
    return r.json()


def schema_required(name: str) -> set[str]:
    """명세 components.schemas.<name>.required — 응답에서 빠진 필드를 잡는다(계약 테스트는 경로만 본다)."""
    spec = yaml.safe_load((Path(__file__).resolve().parents[2] / "docs/api/openapi.yaml").read_text(encoding="utf-8"))
    return set(spec["components"]["schemas"][name]["required"])
