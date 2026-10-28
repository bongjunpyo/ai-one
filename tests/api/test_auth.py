"""BE-04 /auth 7경로 — 계획서 BE-04 테스트 표 + C30 · 토큰 1회용 · 재설정 계정 노출 방지.

    docker compose run --rm app pytest tests/api/test_auth.py -q
"""

import pytest
from sqlalchemy import func, select, text

from server.core import mailer
from server.db.models import AuthRefreshToken, Department, EmailVerification, User
from tests.api.conftest import last_code, schema_required, signup_and_login

A = "/api/v1/auth"
EMAIL = "t1@mjc.ac.kr"
PW = "abcd1234!"


@pytest.fixture(autouse=True)
def _db_and_outbox(db):
    mailer.outbox.clear()
    yield
    mailer.outbox.clear()


def send(client, email=EMAIL, purpose="signup"):
    return client.post(f"{A}/email/code", json={"email": email, "purpose": purpose})


def verify(client, code, email=EMAIL, purpose="signup"):
    return client.post(f"{A}/email/verify", json={"email": email, "purpose": purpose, "code": code})


def verified_token(client, email=EMAIL, purpose="signup"):
    assert send(client, email, purpose).status_code == 200
    r = verify(client, last_code(email), email, purpose)
    assert r.status_code == 200, r.text
    return r.json()["verify_token"]


def signup_body(token, **kw):
    return {"verify_token": token, "password": PW, "school_id": "mjc", "dept_id": "mjc-itc", "entry_year": 2026,
            "consent_privacy": True} | kw


def refresh_with(client, raw):
    """다른 탭·옛 쿠키 흉내 — 쿠키 통을 비우고 그 refresh만 넣어 갱신."""
    client.cookies.clear()
    client.cookies.set("refresh_token", raw)
    return client.post(f"{A}/refresh")


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def err(r):
    return r.json()["error"]


# ── /auth/email/code ─────────────────────────────────────

def test_code_sends_mail_3min(client):
    r = send(client)
    assert r.status_code == 200
    assert r.json() == {"expires_in": 180, "resend_after": 60}
    assert mailer.outbox[-1]["to"] == EMAIL and len(mailer.outbox[-1]["code"]) == 6


def test_code_email_lowercased_and_format(client):
    assert send(client, "T1@MJC.ac.kr").status_code == 200
    assert mailer.outbox[-1]["to"] == EMAIL
    r = send(client, "not-an-email")
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED" and "email" in err(r)["fields"]


def test_code_any_email_200(client):
    """C32 — 학교 메일이 아니어도 받는다. 학교는 가입 때 고른다."""
    r = send(client, "hong@gmail.com")
    assert r.status_code == 200 and r.json() == {"expires_in": 180, "resend_after": 60}
    assert mailer.outbox[-1]["to"] == "hong@gmail.com"


def test_code_taken_email_409(client):
    signup_and_login(client)
    r = send(client)
    assert r.status_code == 409 and err(r)["code"] == "EMAIL_TAKEN"


def test_code_resend_too_soon_429(client, clock):
    send(client)
    clock.advance(seconds=20)
    r = send(client)
    assert r.status_code == 429 and err(r)["code"] == "RESEND_TOO_SOON"
    assert err(r)["details"]["retry_after"] == 40 and r.headers["Retry-After"] == "40"
    clock.advance(seconds=41)
    assert send(client).status_code == 200


def test_code_mail_failure_503_leaves_nothing(client, db, monkeypatch):
    def boom(*a, **k):
        raise mailer.MailUnavailable("x")
    monkeypatch.setattr(mailer, "send_code", boom)
    r = send(client)
    assert r.status_code == 503 and err(r)["code"] == "MAIL_UNAVAILABLE"
    assert db.scalar(select(func.count()).select_from(EmailVerification)) == 0   # 재발송 타이머도 없음
    monkeypatch.undo()
    assert send(client).status_code == 200                                       # 바로 다시 시도 가능


def test_code_reset_unknown_email_same_200_no_mail(client, db):
    r = send(client, "nobody@mjc.ac.kr", "reset_password")
    assert r.status_code == 200 and r.json()["expires_in"] == 180
    assert mailer.outbox == []
    assert db.scalar(select(func.count()).select_from(EmailVerification)) == 0


# ── /auth/email/verify ───────────────────────────────────

def test_verify_wrong_code_returns_attempts_left(client):
    send(client)
    r = verify(client, wrong(last_code(EMAIL)))
    assert r.status_code == 400 and err(r)["code"] == "CODE_INVALID"
    assert err(r)["details"]["attempts_left"] == 4


def test_verify_locked_after_5_wrong(client):
    send(client)
    bad = wrong(last_code(EMAIL))
    for _ in range(5):
        assert verify(client, bad).status_code == 400
    r = verify(client, last_code(EMAIL))                 # 맞는 코드도 잠금 중엔 429
    assert r.status_code == 429 and err(r)["code"] == "CODE_LOCKED"
    assert 0 < err(r)["details"]["retry_after"] <= 900


def test_verify_expired_410(client, clock):
    send(client)
    clock.advance(minutes=4)
    r = verify(client, last_code(EMAIL))
    assert r.status_code == 410 and err(r)["code"] == "CODE_EXPIRED"


def test_verify_without_code_410(client):
    r = verify(client, "123456")
    assert r.status_code == 410


def test_verify_signup_returns_schools(client, db):
    send(client)
    r = verify(client, last_code(EMAIL))
    assert r.status_code == 200
    body = r.json()
    assert body["expires_in"] == 1800 and "school" not in body and "departments" not in body
    [mjc] = body["schools"]                                  # 준비된 학교만 — 11-06까지 명지 하나
    assert (mjc["school_id"], mjc["name"]) == ("mjc", "명지전문대학")
    n = db.scalar(select(func.count()).select_from(Department).where(Department.school_id == "mjc"))
    assert len(mjc["departments"]) == n and mjc["entry_years"] == [2024, 2025, 2026]
    itc = next(d for d in mjc["departments"] if d["dept_id"] == "mjc-itc")
    assert set(itc) == schema_required("Dept")                  # 명세 Dept 그대로 (C31 years_by_entry_year 포함)


def test_verify_signup_lists_only_ready_schools(client, db):
    db.execute(text("INSERT INTO schools (school_id, name, school_type, status) "
                    "VALUES ('zz-test', '준비중대학', 'junior_college', 'preparing')"))
    db.commit()
    try:
        send(client)
        assert [s["school_id"] for s in verify(client, last_code(EMAIL)).json()["schools"]] == ["mjc"]
    finally:
        db.execute(text("DELETE FROM schools WHERE school_id = 'zz-test'"))
        db.commit()


def test_verify_reset_has_no_departments(client):
    signup_and_login(client)
    send(client, purpose="reset_password")
    r = verify(client, last_code(EMAIL), purpose="reset_password")
    assert r.status_code == 200 and "schools" not in r.json()


# ── /auth/signup ─────────────────────────────────────────

@pytest.mark.parametrize("pw", ["abcdefg1", "abcdef1-", "abcd1! x", "ab1!"])
def test_signup_weak_password_400(client, pw):
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), password=pw))
    assert r.status_code == 400 and err(r)["code"] == "WEAK_PASSWORD"


def test_signup_consent_required_400(client):
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), consent_privacy=False))
    assert r.status_code == 400 and err(r)["code"] == "CONSENT_REQUIRED"


def test_signup_invalid_dept_400(client):
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), dept_id="nope"))
    assert r.status_code == 400 and err(r)["code"] == "INVALID_DEPT"


def test_signup_requires_school_id(client):
    body = signup_body(verified_token(client))
    del body["school_id"]
    r = client.post(f"{A}/signup", json=body)
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED" and "school_id" in err(r)["fields"]


def test_signup_unknown_school_400(client):
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), school_id="zz"))
    assert r.status_code == 400 and err(r)["code"] == "INVALID_SCHOOL"


def test_signup_preparing_school_400(client, db):
    db.execute(text("INSERT INTO schools (school_id, name, school_type, status) "
                    "VALUES ('zz-test', '준비중대학', 'junior_college', 'preparing')"))
    db.execute(text("INSERT INTO departments (dept_id, school_id, name, program, years) "
                    "VALUES ('zz-x', 'zz-test', '다른학과', 'regular', 2)"))
    db.commit()
    try:
        r = client.post(f"{A}/signup", json=signup_body(verified_token(client), school_id="zz-test", dept_id="zz-x"))
        assert r.status_code == 400 and err(r)["code"] == "INVALID_SCHOOL"
    finally:
        db.execute(text("DELETE FROM departments WHERE dept_id = 'zz-x'"))
        db.execute(text("DELETE FROM schools WHERE school_id = 'zz-test'"))
        db.commit()


def test_signup_dept_of_other_school_400(client, db):
    db.execute(text("INSERT INTO schools (school_id, name, school_type, status) "
                    "VALUES ('zz-test', '다른대학', 'junior_college', 'ready')"))
    db.execute(text("INSERT INTO departments (dept_id, school_id, name, program, years) "
                    "VALUES ('zz-x', 'zz-test', '다른학과', 'regular', 2)"))
    db.commit()
    try:
        r = client.post(f"{A}/signup", json=signup_body(verified_token(client), dept_id="zz-x"))
        assert r.status_code == 400 and err(r)["code"] == "INVALID_DEPT"
    finally:
        db.execute(text("DELETE FROM departments WHERE dept_id = 'zz-x'"))
        db.execute(text("DELETE FROM schools WHERE school_id = 'zz-test'"))
        db.commit()


def test_signup_gmail_201_me_verification_none(client):
    me = signup_and_login(client, email="hong@gmail.com")
    assert me["school"]["school_id"] == "mjc" and me["email"] == "hong@gmail.com"
    assert me["name"] is None and me["verification"] == {"status": "none", "doc_type": None, "submitted_at": None,
                                                         "decided_at": None, "reject_reason": None}


def test_signup_invalid_entry_year_400(client):
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), entry_year=1999))
    assert r.status_code == 400 and err(r)["code"] == "INVALID_ENTRY_YEAR"


def test_signup_cur_year_over_dept_years_400(client, db):
    years = db.scalar(select(Department.years).where(Department.dept_id == "mjc-itc"))
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), cur_year=years + 1))
    assert r.status_code == 400 and "cur_year" in err(r)["fields"]



def test_signup_cur_year_up_to_curriculum_grades(client):
    """C31: 드론정보 2024는 수업연한 2지만 3학년 과목이 있어 3학년까지 고를 수 있다."""
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), dept_id="mjc-droneinfo",
                                                    entry_year=2024, cur_year=3))
    assert r.status_code == 201, r.text


def test_signup_cur_year_over_curriculum_grades_400(client):
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), dept_id="mjc-droneinfo",
                                                    entry_year=2026, cur_year=3))
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED"
    assert err(r)["fields"]["cur_year"] == "이 학과는 2학년까지예요."

def test_signup_201_sets_two_cookies_and_returns_me(client):
    r = client.post(f"{A}/signup", json=signup_body(verified_token(client), cur_year=1, cur_semester=2, consent_ai=True))
    assert r.status_code == 201
    me = r.json()
    assert me["dept"]["dept_id"] == "mjc-itc" and me["target_job"] is None
    assert me["email"] == EMAIL and me["consent_ai"] is True and me["cur_semester"] == 2
    cookies = r.headers.get_list("set-cookie")
    access = next(c for c in cookies if c.startswith("access_token="))
    refresh = next(c for c in cookies if c.startswith("refresh_token="))
    assert "Path=/api;" in access and "Max-Age=900" in access and "HttpOnly" in access and "SameSite=lax" in access
    assert "Path=/api/v1/auth" in refresh and "Max-Age=1209600" in refresh


def test_signup_email_lowercased(client, db):
    token = verified_token(client, "T1@MJC.ac.kr")
    assert client.post(f"{A}/signup", json=signup_body(token)).status_code == 201
    assert db.scalar(select(User.email)) == EMAIL


def test_signup_verify_token_wrong_purpose_401(client):
    signup_and_login(client)
    token = verified_token(client, purpose="reset_password")
    r = client.post(f"{A}/signup", json=signup_body(token))
    assert r.status_code == 401 and err(r)["code"] == "VERIFY_TOKEN_INVALID"


def test_signup_token_is_single_use(client):
    token = verified_token(client)
    assert client.post(f"{A}/signup", json=signup_body(token, password="x")).status_code == 400   # 실패면 토큰 유지
    assert client.post(f"{A}/signup", json=signup_body(token)).status_code == 201
    r = client.post(f"{A}/signup", json=signup_body(token))
    assert r.status_code == 401 and err(r)["code"] == "VERIFY_TOKEN_INVALID"


def test_signup_password_stored_as_argon2(client, db):
    signup_and_login(client)
    h = db.scalar(select(User.password_hash))
    assert h.startswith("$argon2id$") and PW not in h


# ── /auth/login ──────────────────────────────────────────

def test_login_ok_returns_me_and_cookies(client):
    signup_and_login(client)
    client.cookies.clear()
    r = client.post(f"{A}/login", json={"email": "T1@mjc.ac.kr", "password": PW})
    assert r.status_code == 200 and r.json()["email"] == EMAIL
    assert {c.split("=")[0] for c in r.headers.get_list("set-cookie")} == {"access_token", "refresh_token"}


def test_login_wrong_password_and_unknown_email_same_body(client):
    signup_and_login(client)
    a = client.post(f"{A}/login", json={"email": EMAIL, "password": "wrong1234!"})
    b = client.post(f"{A}/login", json={"email": "nobody@mjc.ac.kr", "password": "wrong1234!"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()
    assert err(a)["code"] == "INVALID_CREDENTIALS"


def test_login_locked_after_5_failures_429(client, clock):
    signup_and_login(client)
    for _ in range(5):
        assert client.post(f"{A}/login", json={"email": EMAIL, "password": "wrong1234!"}).status_code == 401
    r = client.post(f"{A}/login", json={"email": EMAIL, "password": PW})
    assert r.status_code == 429 and err(r)["code"] == "LOGIN_LOCKED"
    assert err(r)["details"]["retry_after"] == 900
    clock.advance(minutes=15, seconds=1)
    assert client.post(f"{A}/login", json={"email": EMAIL, "password": PW}).status_code == 200


def test_validation_error_envelope(client):
    r = client.post(f"{A}/login", json={})
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED"
    assert {"email", "password"} <= set(err(r)["fields"])


# ── /auth/refresh · /auth/logout ─────────────────────────

def test_refresh_rotates_cookies(client, db):
    signup_and_login(client)
    old = client.cookies.get("refresh_token")
    r = client.post(f"{A}/refresh")
    assert r.status_code == 204
    assert client.cookies.get("refresh_token") != old
    assert db.scalar(select(func.count()).select_from(AuthRefreshToken).where(AuthRefreshToken.revoked_at.is_(None))) == 1


def test_refresh_without_cookie_401(client):
    r = client.post(f"{A}/refresh")
    assert r.status_code == 401 and err(r)["code"] == "REFRESH_INVALID"


def test_refresh_old_token_within_30s_ok_after_30s_401(client, clock):
    signup_and_login(client)
    old = client.cookies.get("refresh_token")
    assert client.post(f"{A}/refresh").status_code == 204
    clock.advance(seconds=20)
    assert refresh_with(client, old).status_code == 204   # 다른 탭
    clock.advance(seconds=11)
    r = refresh_with(client, old)
    assert r.status_code == 401 and err(r)["code"] == "REFRESH_INVALID"


def test_refresh_expired_401(client, clock):
    signup_and_login(client)
    clock.advance(days=15)
    assert client.post(f"{A}/refresh").status_code == 401


def test_logout_clears_cookies_and_revokes(client):
    signup_and_login(client)
    old = client.cookies.get("refresh_token")
    r = client.post(f"{A}/logout")
    assert r.status_code == 204
    assert all("Max-Age=0" in c or "expires=" in c.lower() for c in r.headers.get_list("set-cookie"))
    assert refresh_with(client, old).status_code == 401


def test_logout_requires_login_401(client, clock):
    r = client.post(f"{A}/logout")
    assert r.status_code == 401 and err(r)["code"] == "UNAUTHENTICATED"
    signup_and_login(client)
    clock.advance(minutes=16)
    r = client.post(f"{A}/logout")
    assert r.status_code == 401 and err(r)["code"] == "TOKEN_EXPIRED"


# ── /auth/password/reset ─────────────────────────────────

def test_password_reset_revokes_all_sessions(client):
    signup_and_login(client)
    old = client.cookies.get("refresh_token")
    token = verified_token(client, purpose="reset_password")
    r = client.post(f"{A}/password/reset", json={"verify_token": token, "new_password": "newpass9@"})
    assert r.status_code == 204
    assert refresh_with(client, old).status_code == 401
    assert client.post(f"{A}/login", json={"email": EMAIL, "password": PW}).status_code == 401
    assert client.post(f"{A}/login", json={"email": EMAIL, "password": "newpass9@"}).status_code == 200


def test_password_reset_weak_and_signup_token_rejected(client):
    signup_and_login(client)
    token = verified_token(client, purpose="reset_password")
    r = client.post(f"{A}/password/reset", json={"verify_token": token, "new_password": "short"})
    assert r.status_code == 400 and err(r)["code"] == "WEAK_PASSWORD"
    signup_tok = client.post(f"{A}/password/reset", json={"verify_token": "garbage", "new_password": "newpass9@"})
    assert signup_tok.status_code == 401 and err(signup_tok)["code"] == "VERIFY_TOKEN_INVALID"


def test_password_reset_unlocks_login(client):
    signup_and_login(client)
    for _ in range(5):
        client.post(f"{A}/login", json={"email": EMAIL, "password": "wrong1234!"})
    token = verified_token(client, purpose="reset_password")
    assert client.post(f"{A}/password/reset", json={"verify_token": token, "new_password": "newpass9@"}).status_code == 204
    assert client.post(f"{A}/login", json={"email": EMAIL, "password": "newpass9@"}).status_code == 200
