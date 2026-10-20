"""오류 봉투 — 명세 Error: {"error": {code, message, fields?, details?}}."""

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from server.core.errors import INTERNAL_MESSAGE, ApiError, field_path
from server.core.settings import Settings


class Period(BaseModel):
    start: str
    end: str


class EventIn(BaseModel):
    title: str
    period: Period


@pytest.fixture
def probe(app):
    """오류를 일부러 내는 임시 경로 (이 테스트 앱에만 붙는다)."""
    def boom_api():
        raise ApiError(429, "CHAT_RATE_LIMITED", "잠시 후 다시 물어봐 주세요.", details={"retry_after": 42},
                       headers={"Retry-After": "42"})

    def boom_internal():
        raise RuntimeError("password=hunter2")

    def take(body: EventIn):
        return {"ok": True}

    app.add_api_route("/api/v1/_probe/api", boom_api, methods=["GET"])
    app.add_api_route("/api/v1/_probe/internal", boom_internal, methods=["GET"])
    app.add_api_route("/api/v1/_probe/body", take, methods=["POST"])
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_not_found_envelope(client):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"
    assert r.json()["error"]["message"]


def test_method_not_allowed_envelope(client):
    r = client.post("/api/v1/health")
    assert r.status_code == 405
    assert r.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_api_error_envelope(probe):
    r = probe.get("/api/v1/_probe/api")
    assert r.status_code == 429
    assert r.headers["Retry-After"] == "42"
    assert r.json() == {"error": {"code": "CHAT_RATE_LIMITED", "message": "잠시 후 다시 물어봐 주세요.",
                                  "details": {"retry_after": 42}}}


def test_validation_envelope_fields(probe):
    r = probe.post("/api/v1/_probe/body", json={"title": "정처기", "period": {"start": "2026-11-01"}})
    assert r.status_code == 400
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_FAILED"
    assert list(err["fields"]) == ["period.end"]


def test_internal_hides_detail(probe):
    r = probe.get("/api/v1/_probe/internal")
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "INTERNAL", "message": INTERNAL_MESSAGE}}
    assert "hunter2" not in r.text


@pytest.mark.parametrize("loc, expected", [
    (("body", "period", "end"), "period.end"),
    (("query", "job"), "job"),
    (("body",), "body"),
    (("body", "items", 0, "course_id"), "items.0.course_id"),
])
def test_field_path(loc, expected):
    assert field_path(loc) == expected


def test_prod_settings_refuse_dev_secret():
    with pytest.raises(RuntimeError):
        Settings.from_env({"APP_ENV": "prod", "COOKIE_SECURE": "true"})
    with pytest.raises(RuntimeError):
        Settings.from_env({"APP_ENV": "prod", "JWT_SECRET": "x" * 32})
    s = Settings.from_env({"APP_ENV": "prod", "JWT_SECRET": "x" * 32, "COOKIE_SECURE": "true"})
    assert s.is_prod and s.cookie_secure


def test_docs_hidden_in_prod():
    from server.main import create_app
    prod = Settings(app_env="prod", jwt_secret="x" * 32, cookie_secure=True)
    with TestClient(create_app(prod)) as c:
        assert c.get("/api/v1/docs").status_code == 404
        assert c.get("/api/v1/openapi.json").status_code == 200
