"""BE-12 관리자 — 학생 인증 목록 · 가린 사진 · 승인 · 반려 · Pi 명령어 · 결과 메일 (C35).

    docker compose run --rm app pytest -q tests/api/test_admin.py
"""

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from server import admin as cli
from server.core import mailer
from server.db.models import User
from server.services import doc_ocr
from server.services.doc_ocr import TextBox
from tests.api.conftest import signup_and_login

A = "/api/v1/admin/verifications"
STUDENT, OTHER, ADMIN = "t1@mjc.ac.kr", "hong@gmail.com", "admin@example.com"


def box(x0, y0, x1, y1, t):
    return TextBox(points=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], text=t)


def make_admin(db, email: str) -> None:
    db.execute(text("UPDATE users SET is_admin = true WHERE email = :e"), {"e": email})
    db.commit()


def submit(client, name="홍길동"):
    png = cv2.imencode(".png", np.full((200, 400, 3), 255, np.uint8))[1].tobytes()
    r = client.post("/api/v1/me/verification", data={"doc_type": "student_card", "name": name},
                    files={"file": ("card.png", png, "image/png")})
    assert r.status_code == 201, r.text
    return r


def err(r):
    return r.json()["error"]


@pytest.fixture(autouse=True)
def _ocr_and_outbox(monkeypatch):
    monkeypatch.setattr(doc_ocr, "run_ocr", lambda img, det_side=None: [box(10, 10, 200, 40, "명지전문대학"),
                                                         box(10, 60, 200, 90, "성명 홍길동")])
    monkeypatch.setattr(doc_ocr, "find_faces", lambda img: [(330, 50, 380, 100)])
    mailer.outbox.clear()
    yield
    mailer.outbox.clear()


@pytest.fixture
def student(client, db):
    signup_and_login(client, email=STUDENT, approved=False)
    return client


@pytest.fixture
def admin(app, db):
    with TestClient(app) as c:
        signup_and_login(c, email=ADMIN, approved=False)
        make_admin(db, ADMIN)
        yield c


@pytest.fixture
def pending(student, admin):
    """학생 1명 제출 → 관리자 목록의 그 요청."""
    submit(student)
    [item] = admin.get(A).json()["items"]
    return item


def results(email: str) -> list[dict]:
    return [m for m in mailer.outbox if m["to"] == email and "code" not in m]


# ── 권한 ─────────────────────────────────────────────────

def test_admin_routes_403_for_normal_user(student):
    for method, path, body in (("GET", A, None), ("GET", f"{A}/1/image", None), ("POST", f"{A}/1/approve", None),
                               ("POST", f"{A}/1/reject", {"reason": "x"})):
        r = student.request(method, path, json=body)
        assert r.status_code == 403 and err(r)["code"] == "FORBIDDEN", (method, path)


def test_admin_routes_401_without_login(client, db):
    assert client.get(A).status_code == 401


# ── 목록 · 사진 ──────────────────────────────────────────

def test_list_pending_oldest_first(student, admin, app, clock):
    submit(student)
    clock.advance(minutes=1)
    with TestClient(app) as other:
        signup_and_login(other, email=OTHER, approved=False)
        submit(other, name="김철수")
    items = admin.get(A).json()["items"]
    assert [i["email"] for i in items] == [STUDENT, OTHER]
    first = items[0]
    assert set(first) == {"verification_id", "user_id", "email", "school", "doc_type", "claimed_name", "school_match",
                          "name_match", "status", "reject_reason", "created_at", "decided_at", "has_image"}
    assert (first["school"], first["claimed_name"], first["status"], first["has_image"]) == \
        ({"school_id": "mjc", "name": "명지전문대학"}, "홍길동", "pending", True)
    assert (items[0]["name_match"], items[1]["name_match"]) == (True, False)
    assert admin.get(A, params={"status": "approved"}).json()["items"] == []
    assert admin.get(A, params={"status": "x"}).status_code == 400


def test_image_jpeg_no_store(admin, pending):
    r = admin.get(f"{A}/{pending['verification_id']}/image")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.headers["cache-control"] == "no-store" and r.content[:3] == b"\xff\xd8\xff"


def test_unknown_id_404(admin):
    assert admin.get(f"{A}/999999/image").status_code == 404
    assert admin.post(f"{A}/999999/approve").status_code == 404
    r = admin.post(f"{A}/999999/reject", json={"reason": "x"})
    assert r.status_code == 404 and err(r)["code"] == "NOT_FOUND"


# ── 승인 · 반려 ──────────────────────────────────────────

def test_approve_sets_name_and_deletes_image(student, admin, pending):
    vid = pending["verification_id"]
    r = admin.post(f"{A}/{vid}/approve")
    assert r.status_code == 200
    assert (r.json()["status"], r.json()["has_image"]) == ("approved", False) and r.json()["decided_at"]
    me = student.get("/api/v1/me").json()
    assert me["name"] == "홍길동" and me["verification"]["status"] == "approved"
    assert admin.get(f"{A}/{vid}/image").status_code == 404
    [mail] = results(STUDENT)
    assert mail["subject"] == "[fde] 학교 인증 결과" and "완료" in mail["body"]


def test_approve_twice_409(admin, pending):
    vid = pending["verification_id"]
    assert admin.post(f"{A}/{vid}/approve").status_code == 200
    r = admin.post(f"{A}/{vid}/approve")
    assert r.status_code == 409 and err(r)["code"] == "ALREADY_DECIDED"
    r = admin.post(f"{A}/{vid}/reject", json={"reason": "x"})
    assert r.status_code == 409 and err(r)["code"] == "ALREADY_DECIDED"


def test_approved_user_cannot_resubmit(student, admin, pending):
    admin.post(f"{A}/{pending['verification_id']}/approve")
    r = student.post("/api/v1/me/verification", data={"doc_type": "student_card", "name": "홍길동"},
                     files={"file": ("a.png", b"\x89PNG\r\n\x1a\n", "image/png")})
    assert r.status_code == 409 and err(r)["code"] == "VERIFICATION_EXISTS"


def test_reject_then_resubmit(student, admin, pending, db):
    reason = "서류의 학교 이름이 보이지 않아요. 다시 찍어 주세요."
    r = admin.post(f"{A}/{pending['verification_id']}/reject", json={"reason": reason})
    assert r.status_code == 200 and (r.json()["status"], r.json()["reject_reason"]) == ("rejected", reason)
    mine = student.get("/api/v1/me/verification").json()
    assert (mine["status"], mine["reject_reason"]) == ("rejected", reason)
    assert student.get("/api/v1/me").json()["name"] is None
    [mail] = results(STUDENT)
    assert "반려" in mail["body"] and reason in mail["body"]
    assert submit(student).json()["status"] == "pending"


@pytest.mark.parametrize("body", [{"reason": ""}, {"reason": "   "}, {"reason": "가" * 201}, {}])
def test_reject_reason_required_400(admin, pending, body):
    r = admin.post(f"{A}/{pending['verification_id']}/reject", json=body)
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED"


def test_decided_by_is_admin(admin, pending, db):
    admin.post(f"{A}/{pending['verification_id']}/approve")
    admin_id = db.scalar(select(User.user_id).where(User.email == ADMIN))
    assert db.execute(text("SELECT decided_by FROM student_verifications")).scalar() == admin_id


# ── Pi 명령어 ────────────────────────────────────────────

def test_cli_grant_list_approve(seeded, test_settings, student, db, capsys):
    submit(student)
    assert cli.main(["grant", STUDENT], engine=seeded, cfg=test_settings) == 0
    db.expire_all()
    assert db.scalar(select(User.is_admin).where(User.email == STUDENT)) is True
    assert cli.main(["grant", "nobody@example.com"], engine=seeded, cfg=test_settings) == 1
    capsys.readouterr()
    assert cli.main(["list"], engine=seeded, cfg=test_settings) == 0
    out = capsys.readouterr().out
    vid = db.execute(text("SELECT verification_id FROM student_verifications")).scalar()
    assert f"#{vid}" in out and "명지전문대학" in out and "학생증" in out
    assert "홍길동" not in out and STUDENT not in out                      # 이름 · 이메일은 출력하지 않는다
    assert cli.main(["approve", str(vid)], engine=seeded, cfg=test_settings) == 0
    assert student.get("/api/v1/me").json()["verification"]["status"] == "approved"
    assert cli.main(["approve", str(vid)], engine=seeded, cfg=test_settings) == 1             # 이미 처리함


def test_cli_reject(seeded, test_settings, student, db):
    submit(student)
    vid = db.execute(text("SELECT verification_id FROM student_verifications")).scalar()
    assert cli.main(["reject", str(vid), "다시 찍어 주세요."], engine=seeded, cfg=test_settings) == 0
    assert student.get("/api/v1/me/verification").json()["reject_reason"] == "다시 찍어 주세요."
    assert [m["to"] for m in mailer.outbox if "code" not in m] == [STUDENT]       # 테스트 설정 → outbox만
