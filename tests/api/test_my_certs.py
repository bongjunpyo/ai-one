"""BE-09 내 자격증 상태 — GET /me/certs · PUT · DELETE /me/certs/{cert_id} (명세 my-certs · 계획서 BE-09 테스트 표).
회차는 적재 데이터의 정보처리산업기사(qnet-2290) 2026년 회차 — test_events와 같다.
"""
from datetime import date

import pytest
from sqlalchemy import select

from server.core.deps import today_dep
from server.db.models import ExamRound
from tests.api.conftest import schema_required, signup_and_login

M = "/api/v1/me/certs"
CERT = "qnet-2290"          # 정보처리산업기사


def err(r):
    return r.json()["error"]


@pytest.fixture
def rounds(db) -> dict[int, int]:
    rows = db.scalars(select(ExamRound).where(ExamRound.cert_id == CERT, ExamRound.impl_year == 2026))
    return {r.impl_seq: r.round_id for r in rows}


def other_round(db) -> int:
    return db.scalar(select(ExamRound.round_id).where(ExamRound.cert_id.is_not(None), ExamRound.cert_id != CERT).limit(1))


def test_my_certs_require_login(client, db):
    assert client.get(M).status_code == 401
    assert client.put(f"{M}/{CERT}", json={"status": "acquired"}).status_code == 401
    assert client.delete(f"{M}/{CERT}").status_code == 401


def test_put_cert_acquired_then_list(client, db):
    signup_and_login(client)
    r = client.put(f"{M}/{CERT}", json={"status": "acquired", "acquired_on": "2026-09-10"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert schema_required("UserCert") <= b.keys()
    assert b["cert"] == {"cert_id": CERT, "name": "정보처리산업기사", "grade": "산업기사", "kind": "exam",
                         "source": "qnet_tech"}
    assert (b["status"], b["acquired_on"], b["self_reported"], b["target_round"]) == ("acquired", "2026-09-10", True, None)
    items = client.get(M).json()["items"]
    assert items == [b]


def test_put_cert_overwrites(client, db):
    signup_and_login(client)
    client.put(f"{M}/{CERT}", json={"status": "preparing", "score": 70})
    r = client.put(f"{M}/{CERT}", json={"status": "acquired", "acquired_on": "2026-09-10"})
    assert r.status_code == 200, r.text
    items = client.get(M).json()["items"]
    assert [(i["cert"]["cert_id"], i["status"], i["score"]) for i in items] == [(CERT, "acquired", None)]


def test_put_cert_with_round_brief(client, db, rounds):
    signup_and_login(client)
    r = client.put(f"{M}/{CERT}", json={"status": "preparing", "target_round_id": rounds[3]})
    assert r.status_code == 200, r.text
    tr = r.json()["target_round"]
    assert schema_required("RoundBrief") <= tr.keys()
    assert (tr["round_id"], tr["phase"]) == (rounds[3], "written")
    r = client.put(f"{M}/{CERT}", json={"status": "written_passed", "target_round_id": rounds[3]})
    assert r.json()["target_round"]["phase"] == "practical"


def test_target_round_reg_is_extra_after_regular_closes(client, app, db):
    """C19 — 정기 접수가 끝나고 추가접수가 남았으면 추가접수 기간을 보여 준다(rounds.next_round와 같은 기준, 리뷰 11-02)."""
    signup_and_login(client)
    rid = db.scalar(select(ExamRound.round_id).where(ExamRound.cert_id == "lang-toeic", ExamRound.impl_seq == 581))
    app.dependency_overrides[today_dep] = lambda: date(2026, 10, 20)     # 581회 정기 ~10-19 · 추가 10-21~10-28
    r = client.put(f"{M}/lang-toeic", json={"status": "preparing", "target_round_id": rid})
    assert r.status_code == 200, r.text
    want = {"start": "2026-10-21", "end": "2026-10-28"}
    assert r.json()["target_round"]["reg"] == want
    assert client.get(M).json()["items"][0]["target_round"]["reg"] == want


def test_put_cert_invalid_round_400(client, db):
    signup_and_login(client)
    r = client.put(f"{M}/{CERT}", json={"status": "preparing", "target_round_id": other_round(db)})
    assert r.status_code == 400
    assert err(r)["code"] == "INVALID_ROUND"
    assert client.get(M).json()["items"] == []


def test_put_cert_bad_status_400(client, db):
    signup_and_login(client)
    r = client.put(f"{M}/{CERT}", json={"status": "passed"})
    assert r.status_code == 400
    assert err(r)["code"] == "VALIDATION_FAILED"


def test_put_cert_unknown_404(client, db):
    signup_and_login(client)
    assert client.put(f"{M}/nope", json={"status": "interested"}).status_code == 404


def test_delete_cert_404(client, db):
    signup_and_login(client)
    assert client.delete(f"{M}/{CERT}").status_code == 404
    client.put(f"{M}/{CERT}", json={"status": "interested"})
    assert client.delete(f"{M}/{CERT}").status_code == 204
    assert client.get(M).json()["items"] == []


def test_other_user_cannot_see_or_delete(client, db):
    signup_and_login(client)
    client.put(f"{M}/{CERT}", json={"status": "acquired", "acquired_on": "2026-09-10"})
    client.post("/api/v1/auth/logout")
    signup_and_login(client, email="t2@mjc.ac.kr")
    assert client.get(M).json()["items"] == []
    assert client.delete(f"{M}/{CERT}").status_code == 404
    client.post("/api/v1/auth/logout")
    r = client.post("/api/v1/auth/login", json={"email": "t1@mjc.ac.kr", "password": "abcd1234!"})
    assert r.status_code == 200, r.text
    assert [i["status"] for i in client.get(M).json()["items"]] == ["acquired"]
