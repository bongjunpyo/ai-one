"""BE-13 승인 전 사용 막기 (C40) · Me.is_admin (C41).

학생 인증이 승인되기 전(users.verified_at 없음)이고 관리자도 아니면 학교 자료 · 내 자료 경로가 403 VERIFICATION_REQUIRED.
막는 경로는 명세에서 403이 VerificationRequired인 operation 전부 — 명세에 경로가 늘면 이 테스트도 따라 는다.

    docker compose run --rm app pytest -q tests/api/test_verification_gate.py
"""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from server import admin as cli
from tests.api.conftest import approve, signup_and_login
from tests.api.test_openapi_contract import PENDING

ROOT = Path(__file__).resolve().parents[2]
V = "/api/v1"
GATE = {"$ref": "#/components/responses/VerificationRequired"}
PARAMS = {"{dept_id}": "mjc-itc", "{cert_id}": "qnet-2290", "{event_id}": "1", "{activity_id}": "1"}
EVENTS_Q = {"from": "2026-10-01", "to": "2026-10-31"}


def gated_ops() -> list[tuple[str, str]]:
    spec = yaml.safe_load((ROOT / "docs/api/openapi.yaml").read_text(encoding="utf-8"))
    return sorted((m.upper(), p) for p, ops in spec["paths"].items() for m, op in ops.items()
                  if isinstance(op, dict) and op.get("responses", {}).get("403") == GATE)


def fill(path: str) -> str:
    for k, v in PARAMS.items():
        path = path.replace(k, v)
    return V + path


def err(r):
    return r.json()["error"]


def test_spec_gates_24_ops():
    """설계 §5 목록(/depts* · /me/events* · /me/courses · /me/progress · /me/recommendations · /me/todo ·
    /me/certs* · /me/activities* · /me/portfolio.pdf) 23개 + /chat(BE-11 — 학교 공지도 학교 자료) = 명세 24개."""
    ops = gated_ops()
    assert len(ops) == 24
    assert {p.split("/")[1] for _, p in ops} == {"depts", "me", "chat"}
    assert not any(p in ("/me", "/me/password", "/me/verification") for _, p in ops)


@pytest.mark.parametrize("method,path", [op for op in gated_ops() if op not in PENDING])
def test_unapproved_403_on_gated(client, db, method, path):
    signup_and_login(client, approved=False)
    r = client.request(method, fill(path), params=EVENTS_Q if path == "/me/events" and method == "GET" else None,
                       json={} if method in ("POST", "PUT", "PATCH") else None)
    assert r.status_code == 403, (method, path, r.text)
    assert err(r)["code"] == "VERIFICATION_REQUIRED"


def test_unapproved_open_paths(client, db):
    """계정 · 인증 · 공개 자격증은 승인 전에도 된다."""
    signup_and_login(client, approved=False)
    me = client.get(f"{V}/me")
    assert me.status_code == 200 and me.json()["verification"]["status"] == "none"
    assert client.get(f"{V}/me/verification").status_code == 200
    assert client.patch(f"{V}/me", json={"cur_semester": 1}).status_code == 200
    assert client.put(f"{V}/me/password", json={"current_password": "abcd1234!",
                                               "new_password": "efgh5678!"}).status_code == 204
    assert client.get(f"{V}/certs", params={"q": "정보처리"}).status_code == 200
    assert client.get(f"{V}/certs/qnet-2290/rounds").status_code == 200
    assert client.request("DELETE", f"{V}/me", json={"password": "efgh5678!"}).status_code == 204


def linked(client) -> list:
    r = client.get(f"{V}/certs/qnet-2290", params={"dept_id": "mjc-itc"})
    assert r.status_code == 200, r.text
    return [c for subs in r.json()["subjects"].values() for s in subs for c in s["linked_courses"]]


def test_unapproved_cert_detail_without_school_data(client, db):
    """승인 전이면 로그인 전처럼 linked_courses 없음 → 승인 뒤 생긴다."""
    signup_and_login(client, approved=False)
    assert linked(client) == []
    approve(client, "t1@mjc.ac.kr")
    assert linked(client) != []


def test_approved_user_passes(client, db):
    signup_and_login(client, approved=False)
    assert client.get(f"{V}/depts").status_code == 403
    approve(client, "t1@mjc.ac.kr")
    assert client.get(f"{V}/depts").status_code == 200
    assert client.get(f"{V}/me/events", params=EVENTS_Q).status_code == 200
    assert client.get(f"{V}/me/progress").status_code == 200
    assert client.get(f"{V}/me/certs").status_code == 200


def test_admin_passes_without_verification(app, seeded, test_settings, db):
    with TestClient(app) as c:
        signup_and_login(c, email="admin@example.com", approved=False)
        assert c.get(f"{V}/me").json()["is_admin"] is False
        assert c.get(f"{V}/depts").status_code == 403
        assert cli.main(["grant", "admin@example.com"], engine=seeded, cfg=test_settings) == 0
        me = c.get(f"{V}/me").json()
        assert (me["is_admin"], me["verification"]["status"]) == (True, "none")
        assert c.get(f"{V}/depts").status_code == 200
        assert c.get(f"{V}/me/progress").status_code == 200
        assert linked(c) != []


def test_me_is_admin_false_for_student(client, db):
    me = signup_and_login(client)
    assert me["is_admin"] is False                      # 가입 응답도 Me
    assert client.get(f"{V}/me").json()["is_admin"] is False
