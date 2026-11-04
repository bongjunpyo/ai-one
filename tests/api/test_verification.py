"""BE-12 /me/verification — 서류 제출 · 내 상태 · 하루 5회 · 저장 내용 · 관리자 알림 (C32~C35).

OCR · 얼굴 찾기만 가짜로 바꾸고 읽기 · 가리기 · 저장은 진짜로 지난다.

    docker compose run --rm app pytest -q tests/api/test_verification.py
"""

import dataclasses

import cv2
import numpy as np
import pytest
from sqlalchemy import func, select

from server.core import mailer
from server.db.models import StudentVerification, User
from server.services import doc_ocr
from server.services.doc_ocr import TextBox
from tests.api.conftest import signup_and_login

V = "/api/v1/me/verification"
EMAIL, PW = "t1@mjc.ac.kr", "abcd1234!"


def box(x0, y0, x1, y1, text):
    return TextBox(points=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], text=text)


CARD_WORDS = [box(10, 10, 200, 40, "명지전문대학"), box(10, 60, 200, 90, "성명 홍길동"),
              box(10, 110, 300, 140, "학번2026123456")]


def upload(img=None) -> bytes:
    img = np.full((200, 400, 3), 255, np.uint8) if img is None else img
    return cv2.imencode(".png", img)[1].tobytes()


def submit(client, data=None, doc_type="student_card", name="홍길동", filename="card.png", ctype="image/png"):
    return client.post(V, data={"doc_type": doc_type, "name": name},
                       files={"file": (filename, upload() if data is None else data, ctype)})


def err(r):
    return r.json()["error"]


@pytest.fixture(autouse=True)
def _outbox():
    mailer.outbox.clear()
    yield
    mailer.outbox.clear()


@pytest.fixture
def me(client, db):
    return signup_and_login(client, approved=False)


@pytest.fixture
def fake_ocr(monkeypatch):
    monkeypatch.setattr(doc_ocr, "run_ocr", lambda img, det_side=None: list(CARD_WORDS))
    monkeypatch.setattr(doc_ocr, "find_faces", lambda img: [(330, 50, 380, 100)])


@pytest.fixture
def empty_ocr(monkeypatch):
    monkeypatch.setattr(doc_ocr, "run_ocr", lambda img, det_side=None: [])
    monkeypatch.setattr(doc_ocr, "find_faces", lambda img: [])


def rows(db) -> list[StudentVerification]:
    db.expire_all()
    return list(db.scalars(select(StudentVerification)))


def attempts(db) -> int:
    db.expire_all()
    return db.scalar(select(User.verify_attempts))


# ── 조회 ─────────────────────────────────────────────────

def test_get_none_after_signup(client, me):
    r = client.get(V)
    assert r.status_code == 200 and r.json()["status"] == "none" and r.json()["doc_type"] is None


def test_submit_requires_login_401(client, db):
    assert submit(client).status_code == 401
    assert client.get(V).status_code == 401


# ── 제출 ─────────────────────────────────────────────────

def test_submit_201_pending(client, me, fake_ocr):
    r = submit(client)
    assert r.status_code == 201, r.text
    body = r.json()
    assert (body["status"], body["doc_type"], body["decided_at"], body["reject_reason"]) == \
        ("pending", "student_card", None, None)
    assert body["submitted_at"] and client.get(V).json() == body
    assert client.get("/api/v1/me").json()["verification"]["status"] == "pending"


def test_submit_twice_409(client, me, fake_ocr):
    assert submit(client).status_code == 201
    r = submit(client)
    assert r.status_code == 409 and err(r)["code"] == "VERIFICATION_EXISTS"


def test_submit_gif_400_not_counted(client, me, db):
    r = submit(client, data=b"GIF89a" + b"\0" * 64, filename="a.gif", ctype="image/gif")
    assert r.status_code == 400 and err(r)["code"] == "FILE_TYPE"
    assert attempts(db) == 0 and rows(db) == []


def test_submit_too_large_413(client, me, db):
    r = submit(client, data=b"\xff\xd8\xff" + b"\0" * (10 * 1024 * 1024))
    assert r.status_code == 413 and err(r)["code"] == "FILE_TOO_LARGE"
    assert attempts(db) == 0


@pytest.mark.parametrize("name", ["", "   ", "가" * 31])
def test_submit_bad_name_400(client, me, fake_ocr, name):
    r = submit(client, name=name)
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED" and "name" in err(r)["fields"]


def test_submit_bad_doc_type_400(client, me, fake_ocr):
    r = submit(client, doc_type="passport")
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED" and "doc_type" in err(r)["fields"]


def test_submit_student_card_without_face_400(client, me, monkeypatch, db):
    monkeypatch.setattr(doc_ocr, "run_ocr", lambda img, det_side=None: list(CARD_WORDS))
    monkeypatch.setattr(doc_ocr, "find_faces", lambda img: [])
    r = submit(client)
    assert r.status_code == 400 and err(r)["code"] == "DOC_FACE_NOT_FOUND"
    assert rows(db) == [] and attempts(db) == 1


def test_submit_unreadable_counts_and_6th_is_429(client, me, clock, empty_ocr, db):
    for _ in range(5):
        r = submit(client, doc_type="enrollment_cert")
        assert r.status_code == 400 and err(r)["code"] == "DOC_UNREADABLE"
    r = submit(client, doc_type="enrollment_cert")
    assert r.status_code == 429 and err(r)["code"] == "VERIFY_LIMIT"
    assert err(r)["details"]["retry_after"] > 0 and int(r.headers["Retry-After"]) == err(r)["details"]["retry_after"]
    assert attempts(db) == 5                           # 한도에 걸린 요청은 세지 않는다
    clock.advance(hours=24)
    assert client.post("/api/v1/auth/refresh").status_code == 204     # access 15분 → 다시 받기
    r = submit(client, doc_type="enrollment_cert")
    assert r.status_code == 400 and err(r)["code"] == "DOC_UNREADABLE" and attempts(db) == 1


def test_rejected_can_resubmit(client, me, fake_ocr, db):
    assert submit(client).status_code == 201
    [row] = rows(db)
    row.status, row.reject_reason, row.masked_image = "rejected", "다시 찍어 주세요.", None
    db.commit()
    r = submit(client)
    assert r.status_code == 201 and r.json()["status"] == "pending" and len(rows(db)) == 2


# ── 저장 내용 (C34) ──────────────────────────────────────

def test_stored_row_has_no_original_or_ocr_text(client, me, db, fake_ocr):
    data = upload()
    assert submit(client, data=data).status_code == 201
    [row] = rows(db)
    assert row.masked_image and row.masked_image[:3] == b"\xff\xd8\xff" and row.masked_image != data
    assert (row.claimed_name, row.school_id, row.school_match, row.name_match) == ("홍길동", "mjc", True, True)
    strings = [v for v in vars(row).values() if isinstance(v, str)]
    assert not any("2026123456" in s or "명지전문대학" in s for s in strings)
    img = cv2.imdecode(np.frombuffer(row.masked_image, np.uint8), cv2.IMREAD_COLOR)
    assert img[110:140, 10:300].mean() < 10 and img[50:100, 330:380].mean() < 10   # 학번 · 얼굴


def test_name_mismatch_still_pending(client, me, db, fake_ocr):
    r = submit(client, name="김철수")
    assert r.status_code == 201
    [row] = rows(db)
    assert (row.school_match, row.name_match) == (True, False)


def test_admin_notice_mail_has_no_name(client, app, me, fake_ocr):
    app.state.settings = dataclasses.replace(app.state.settings, admin_notify_email="admin@example.com")
    assert submit(client).status_code == 201
    m = mailer.outbox[-1]
    assert m["to"] == "admin@example.com" and "#" in m["subject"]
    assert "홍길동" not in m["subject"] + m["body"] and EMAIL not in m["subject"] + m["body"]
    assert "학생증" in m["body"] and "명지전문대학" in m["body"]


def test_no_admin_notice_without_setting(client, me, fake_ocr):
    assert submit(client).status_code == 201
    assert mailer.outbox == [m for m in mailer.outbox if "code" in m]


def test_delete_me_removes_verifications(client, me, db, fake_ocr):
    assert submit(client).status_code == 201
    r = client.request("DELETE", "/api/v1/me", json={"password": PW})
    assert r.status_code == 204
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(StudentVerification)) == 0


def test_concurrent_submit_hits_unique_index_409(client, me, db, monkeypatch):
    """두 탭에서 거의 같이 제출 — 둘 다 409 검사를 지난 뒤 OCR 중에 다른 요청이 먼저 저장하면 유니크 인덱스로 409."""
    def ocr_while_other_tab_saves(img):
        db.add(StudentVerification(user_id=me["user_id"], school_id="mjc", doc_type="student_card",
                                   claimed_name="홍길동", school_match=True, name_match=True, masked_image=b"x"))
        db.commit()
        return list(CARD_WORDS)
    monkeypatch.setattr(doc_ocr, "run_ocr", ocr_while_other_tab_saves)
    monkeypatch.setattr(doc_ocr, "find_faces", lambda img: [(330, 50, 380, 100)])
    r = submit(client)
    assert r.status_code == 409 and err(r)["code"] == "VERIFICATION_EXISTS" and len(rows(db)) == 1


def test_limit_reads_fresh_row_under_lock(me, db, seeded, test_settings, clock, empty_ocr):
    """동시 요청 — 로그인 확인 때 읽은 사용자 행이 낡아도, 잠근 뒤 다시 읽어 한도를 센다(병렬로 한도 우회 금지)."""
    from sqlalchemy.orm import Session

    from server.core.errors import ApiError
    from server.services import verification as svc
    user = db.get(User, me["user_id"])                       # 요청 A가 로그인 확인 때 읽은 행 (시도 0)
    assert user.verify_attempts == 0
    with Session(seeded) as other:                           # 그 사이 다른 요청들이 5번을 다 씀
        other.get(User, me["user_id"]).verify_attempts = 5
        other.get(User, me["user_id"]).verify_attempts_since = clock.now
        other.commit()
    with pytest.raises(ApiError) as e:
        svc.submit(db, user, "enrollment_cert", "홍길동", upload(), clock.now, test_settings)
    assert e.value.code == "VERIFY_LIMIT"
