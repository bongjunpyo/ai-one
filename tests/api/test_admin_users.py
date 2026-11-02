"""BE-13 관리자 회원 탈퇴 처리 — GET /admin/users · DELETE /admin/users/{user_id} (C41).

    docker compose run --rm app pytest -q tests/api/test_admin_users.py
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from server.db.models import AuthRefreshToken, EmailVerification, StudentVerification, User, UserEvent
from server.services import members
from tests.api.conftest import schema_required, signup_and_login
from tests.api.test_admin import make_admin

U = "/api/v1/admin/users"
ADMIN, S1, S2 = "admin@example.com", "t1@mjc.ac.kr", "Hong.Gil@gmail.com"


def err(r):
    return r.json()["error"]


@pytest.fixture
def admin(app, db):
    with TestClient(app) as c:
        signup_and_login(c, email=ADMIN, approved=False)
        make_admin(db, ADMIN)
        yield c


@pytest.fixture
def students(app, db, clock):
    """S1(승인 · 일정 1개) → 1분 뒤 S2(승인 전). 로그인된 클라이언트 둘."""
    with TestClient(app) as a, TestClient(app) as b:
        signup_and_login(a, email=S1)
        r = a.post("/api/v1/me/events", json={"kind": "project", "title": "졸업작품", "key_date": "2026-10-20"})
        assert r.status_code == 201, r.text
        clock.advance(minutes=1)
        signup_and_login(b, email=S2, approved=False)
        yield a, b


def uid(db, email: str) -> int:
    return db.scalar(select(User.user_id).where(User.email == email.lower()))


# ── 권한 ─────────────────────────────────────────────────

def test_403_for_normal_user(students):
    a, _ = students
    assert err(a.get(U))["code"] == "FORBIDDEN"
    r = a.delete(f"{U}/1")
    assert r.status_code == 403 and err(r)["code"] == "FORBIDDEN"


def test_401_without_login(client, db):
    assert client.get(U).status_code == 401


# ── 목록 ─────────────────────────────────────────────────

def test_list_newest_first(admin, students, db):
    items = admin.get(U).json()["items"]
    assert [i["email"] for i in items] == [S2.lower(), S1, ADMIN]
    assert all(set(i) == schema_required("AdminUser") for i in items)
    s2, s1, adm = items
    assert (s1["verification_status"], s1["is_admin"], s1["dept"], s1["entry_year"]) == \
        ("none", False, {"dept_id": "mjc-itc", "name": "정보통신공학과"}, 2026)
    assert (s2["name"], s2["school"]) == (None, {"school_id": "mjc", "name": "명지전문대학"})
    assert (adm["is_admin"], adm["verification_status"], adm["name"]) == (True, "none", None)


def test_list_status_and_name_follow_verification(admin, students, db):
    db.execute(text("UPDATE users SET name = '홍길동' WHERE email = :e"), {"e": S1})
    db.commit()
    s1 = next(i for i in admin.get(U).json()["items"] if i["email"] == S1)
    assert s1["name"] == "홍길동"


def test_list_q_partial_case_insensitive(admin, students):
    assert [i["email"] for i in admin.get(U, params={"q": "GIL"}).json()["items"]] == [S2.lower()]
    assert [i["email"] for i in admin.get(U, params={"q": "mjc.ac"}).json()["items"]] == [S1]
    assert admin.get(U, params={"q": "%"}).json()["items"] == []          # LIKE 와일드카드는 글자 그대로
    assert admin.get(U, params={"q": ""}).status_code == 400
    assert admin.get(U, params={"q": "x" * 101}).status_code == 400


# ── 탈퇴 처리 ────────────────────────────────────────────

def counts(db, user_id: int, email: str) -> tuple[int, ...]:
    return (db.scalar(select(func.count()).select_from(User).where(User.user_id == user_id)),
            db.scalar(select(func.count()).select_from(UserEvent).where(UserEvent.user_id == user_id)),
            db.scalar(select(func.count()).select_from(AuthRefreshToken).where(AuthRefreshToken.user_id == user_id)),
            db.scalar(select(func.count()).select_from(StudentVerification)
                      .where(StudentVerification.user_id == user_id)),
            db.scalar(select(func.count()).select_from(EmailVerification).where(EmailVerification.email == email)))


def test_delete_user_like_delete_me(admin, students, db):
    a, _ = students
    s1 = uid(db, S1)
    db.execute(text("INSERT INTO student_verifications (user_id, school_id, doc_type, claimed_name, school_match, "
                    "name_match, status, created_at) VALUES (:u, 'mjc', 'student_card', '홍길동', true, true, "
                    "'rejected', now())"), {"u": s1})
    db.commit()
    assert counts(db, s1, S1)[1:] != (0, 0, 0, 0)
    r = admin.delete(f"{U}/{s1}")
    assert r.status_code == 204, r.text
    db.expire_all()
    assert counts(db, s1, S1) == (0, 0, 0, 0, 0)
    assert a.get("/api/v1/me").status_code == 401                               # 남은 쿠키로도 못 쓴다
    r = a.post("/api/v1/auth/login", json={"email": S1, "password": "abcd1234!"})
    assert r.status_code == 401
    assert [i["email"] for i in admin.get(U).json()["items"]] == [S2.lower(), ADMIN]


def test_delete_admin_409(admin, students, db):
    make_admin(db, S1)
    for email in (S1, ADMIN):                                                  # 다른 관리자 · 자기 자신
        r = admin.delete(f"{U}/{uid(db, email)}")
        assert r.status_code == 409 and err(r)["code"] == "CANNOT_DELETE_ADMIN", email
    assert uid(db, S1) is not None


def test_delete_missing_404(admin, db):
    r = admin.delete(f"{U}/999999")
    assert r.status_code == 404 and err(r)["code"] == "NOT_FOUND"


def test_delete_logs_user_id_only(admin, students, db, caplog, monkeypatch):
    """로그에 이메일 · 이름을 남기지 않는다 (결정 41)."""
    # 테스트 DB를 올릴 때 alembic env.py의 fileConfig가 이미 있던 로거를 꺼 둔다(운영은 alembic이 따로 돈다)
    monkeypatch.setattr(members.log, "disabled", False)
    s1 = uid(db, S1)
    with caplog.at_level("INFO"):
        assert admin.delete(f"{U}/{s1}").status_code == 204
    assert f"#{s1}" in caplog.text and S1 not in caplog.text
