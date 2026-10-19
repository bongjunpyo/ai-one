"""명세(docs/api/openapi.yaml) ↔ 서버 라우트 계약.

- 명세에 있는데 아직 안 만든 경로는 PENDING에 둔다. 경로를 만들면 PENDING에서 지워야 테스트가 통과한다.
- 명세에 없는 /api/v1 경로가 서버에 생기면 실패한다 — 명세 PR이 먼저다 (CLAUDE.md "계약 먼저").
"""

from pathlib import Path

import yaml

from server.main import API_PREFIX, create_app

ROOT = Path(__file__).resolve().parents[2]
METHODS = ("get", "post", "put", "patch", "delete")

PENDING = {
    ("POST", "/auth/email/code"),
    ("POST", "/auth/email/verify"),
    ("POST", "/auth/signup"),
    ("POST", "/auth/login"),
    ("POST", "/auth/refresh"),
    ("POST", "/auth/logout"),
    ("POST", "/auth/password/reset"),
    ("GET", "/me"),
    ("PATCH", "/me"),
    ("DELETE", "/me"),
    ("PUT", "/me/password"),
    ("GET", "/depts"),
    ("GET", "/depts/{dept_id}/jobs"),
    ("GET", "/depts/{dept_id}/roadmap"),
    ("GET", "/depts/{dept_id}/certs"),
    ("GET", "/certs"),
    ("GET", "/certs/{cert_id}"),
    ("GET", "/certs/{cert_id}/rounds"),
    ("GET", "/me/events"),
    ("POST", "/me/events"),
    ("PATCH", "/me/events/{event_id}"),
    ("DELETE", "/me/events/{event_id}"),
    ("GET", "/me/courses"),
    ("PUT", "/me/courses"),
    ("GET", "/me/progress"),
    ("GET", "/me/recommendations"),
    ("GET", "/me/todo"),
    ("GET", "/me/certs"),
    ("PUT", "/me/certs/{cert_id}"),
    ("DELETE", "/me/certs/{cert_id}"),
    ("GET", "/me/activities"),
    ("POST", "/me/activities"),
    ("PATCH", "/me/activities/{activity_id}"),
    ("DELETE", "/me/activities/{activity_id}"),
    ("POST", "/me/activities/draft"),
    ("POST", "/me/activities/{activity_id}/polish"),
    ("POST", "/me/portfolio.pdf"),
}


def spec_ops() -> set[tuple[str, str]]:
    spec = yaml.safe_load((ROOT / "docs/api/openapi.yaml").read_text(encoding="utf-8"))
    return {(m.upper(), p) for p, ops in spec["paths"].items() for m in ops if m in METHODS}


def app_ops() -> set[tuple[str, str]]:
    """서버가 만든 OpenAPI의 경로. app.routes를 직접 훑으면 FastAPI 버전에 따라 include된 라우터가 감싸져
    빈 집합이 나온다(0.148에서 확인) — 공개 API인 app.openapi()로 본다. include_in_schema=False 경로는 쓰지 않는다."""
    paths = create_app().openapi()["paths"]
    return {(m.upper(), p.removeprefix(API_PREFIX)) for p, ops in paths.items() for m in ops
            if m in METHODS and p.startswith(API_PREFIX)}


def test_app_ops_sees_routes():
    assert ("GET", "/health") in app_ops(), "라우트를 하나도 못 읽으면 아래 계약 테스트가 헛돈다"


def test_pending_is_in_spec():
    assert PENDING - spec_ops() == set(), "PENDING에 명세에 없는 경로가 있다"


def test_spec_routes_mounted():
    missing = spec_ops() - PENDING - app_ops()
    assert missing == set(), f"명세에 있는데 서버에 없다 (만들거나 PENDING에 둔다): {sorted(missing)}"


def test_pending_not_mounted():
    done = PENDING & app_ops()
    assert done == set(), f"만든 경로는 PENDING에서 지운다: {sorted(done)}"


def test_no_undocumented_routes():
    extra = app_ops() - spec_ops()
    assert extra == set(), f"명세에 없는 경로 (명세 PR 먼저): {sorted(extra)}"
