"""BE-05 /me 4경로 — 계획서 BE-05 테스트 표 + 학과 변경 규칙 · 탈퇴 전체 삭제 · 비밀번호 변경 후 이 기기 유지."""

import pytest
from sqlalchemy import select, text

from server.db.models import Department, User
from tests.api.conftest import schema_required, signup_and_login

M = "/api/v1/me"
A = "/api/v1/auth"
EMAIL, PW = "t1@mjc.ac.kr", "abcd1234!"
JOB = "시스템응용SW개발엔지니어"


def err(r):
    return r.json()["error"]


@pytest.fixture
def me(client, db):
    return signup_and_login(client)


def refresh_with(client, raw):
    client.cookies.clear()
    client.cookies.set("refresh_token", raw)
    return client.post(f"{A}/refresh")


# ── GET /me ──────────────────────────────────────────────

def test_me_without_cookie_401_unauthenticated(client, db):
    r = client.get(M)
    assert r.status_code == 401 and err(r)["code"] == "UNAUTHENTICATED"


def test_me_expired_access_401_token_expired(client, me, clock):
    clock.advance(minutes=16)
    r = client.get(M)
    assert r.status_code == 401 and err(r)["code"] == "TOKEN_EXPIRED"


def test_me_returns_me(client, me):
    r = client.get(M)
    assert r.status_code == 200 and r.json() == me
    assert r.json()["target_job"] is None


# ── PATCH /me ────────────────────────────────────────────

def test_patch_job_returns_job_object(client, me):
    r = client.patch(M, json={"target_job": "시스템 응용 SW개발 엔지니어"})     # 공백 있어도 job_key로
    assert r.status_code == 200
    job = r.json()["target_job"]
    assert job["job_key"] == JOB and job["course_count"] == 14 and job["credits"] == 42
    assert client.get(M).json()["target_job"]["job_key"] == JOB


def test_patch_invalid_job_400(client, me):
    r = client.patch(M, json={"target_job": "없는직무"})
    assert r.status_code == 400 and err(r)["code"] == "INVALID_JOB"


def test_patch_job_null_clears(client, me):
    client.patch(M, json={"target_job": JOB})
    assert client.patch(M, json={"target_job": None}).json()["target_job"] is None


def test_patch_dept_change_clears_job(client, me, db):
    client.patch(M, json={"target_job": JOB})
    other = db.scalars(select(Department.dept_id).where(Department.school_id == "mjc", Department.program == "regular",
                                                        Department.dept_id != "mjc-itc")
                       .where(text("EXISTS (SELECT 1 FROM curricula c WHERE c.dept_id = departments.dept_id "
                                   "AND c.entry_year = 2026)"))).first()
    r = client.patch(M, json={"dept_id": other})
    assert r.status_code == 200
    assert r.json()["dept"]["dept_id"] == other and r.json()["target_job"] is None


def test_patch_invalid_dept_and_entry_year(client, me):
    r = client.patch(M, json={"dept_id": "nope"})
    assert r.status_code == 400 and err(r)["code"] == "INVALID_DEPT"
    r = client.patch(M, json={"entry_year": 1999})
    assert r.status_code == 400 and err(r)["code"] == "INVALID_ENTRY_YEAR"


def test_patch_entry_year_must_exist_exactly(client, me):
    r = client.patch(M, json={"entry_year": 2027})      # 조회(B5)와 달리 저장은 정확한 연도만
    assert r.status_code == 400 and err(r)["code"] == "INVALID_ENTRY_YEAR"
    assert client.patch(M, json={"entry_year": 2025}).json()["entry_year"] == 2025



def test_me_dept_has_required_fields(client, me):
    assert schema_required("Dept") <= set(client.get(M).json()["dept"])


def test_patch_cur_year_follows_entry_year_curriculum(client, db):
    """C31: 학년 상한은 바꾼 뒤의 학과 · 입학년도 교육과정 기준. 넘으면 400 — 자동으로 지우지 않는다."""
    signup_and_login(client, dept_id="mjc-droneinfo", entry_year=2024)
    assert client.patch(M, json={"cur_year": 3}).status_code == 200
    r = client.patch(M, json={"entry_year": 2026})
    assert r.status_code == 400 and err(r)["fields"]["cur_year"] == "이 학과는 2학년까지예요."
    assert client.patch(M, json={"entry_year": 2026, "cur_year": 2}).status_code == 200

def test_patch_cur_year_over_new_dept_years_400(client, me, db):
    years = db.scalar(select(Department.years).where(Department.dept_id == "mjc-itc"))
    assert client.patch(M, json={"cur_year": years}).status_code == 200
    one_year = db.scalars(select(Department.dept_id).where(Department.school_id == "mjc", Department.years == 1)
                          .where(text("EXISTS (SELECT 1 FROM curricula c WHERE c.dept_id = departments.dept_id "
                                      "AND c.entry_year = 2026)"))).first()
    if one_year is None or years <= 1:
        pytest.skip("1년제 학과 없음")
    r = client.patch(M, json={"dept_id": one_year})
    assert r.status_code == 400 and "cur_year" in err(r)["fields"]
    assert client.patch(M, json={"dept_id": one_year, "cur_year": 1}).status_code == 200


def test_patch_validation(client, me):
    for body in ({}, {"dept_id": None}, {"entry_year": None}, {"consent_ai": None}, {"email": "x@mjc.ac.kr"},
                 {"cur_semester": 3}, {"cur_year": 5}):
        r = client.patch(M, json=body)
        assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED", body


def test_patch_semester_and_consent_ai_keeps_first_time(client, me, db, clock):
    r = client.patch(M, json={"cur_year": 2, "cur_semester": 1, "consent_ai": True})
    assert r.status_code == 200 and r.json()["consent_ai"] is True and r.json()["cur_semester"] == 1
    first = db.scalar(select(User.consent_ai_at))
    clock.advance(minutes=5)                                         # access 15분 안
    client.patch(M, json={"consent_ai": True})
    db.expire_all()
    assert db.scalar(select(User.consent_ai_at)) == first
    assert client.patch(M, json={"consent_ai": False}).json()["consent_ai"] is False
    assert client.patch(M, json={"cur_semester": None}).json()["cur_semester"] is None


# ── DELETE /me ───────────────────────────────────────────

def test_delete_wrong_password_401(client, me):
    r = client.request("DELETE", M, json={"password": "wrong1234!"})
    assert r.status_code == 401 and err(r)["code"] == "INVALID_CREDENTIALS"
    assert client.get(M).status_code == 200


def test_delete_cascades_tokens(client, me, db):
    uid = me["user_id"]
    with db.begin():
        db.execute(text("INSERT INTO user_events (user_id, kind, title, key_date) VALUES (:u,'project','캡스톤','2026-11-30')"), {"u": uid})
        db.execute(text("INSERT INTO user_courses (user_id, course_id, status) VALUES (:u,'mjc-itc-x','completed')"), {"u": uid})
        db.execute(text("INSERT INTO user_certs (user_id, cert_id, status) SELECT :u, cert_id, 'acquired' FROM certifications LIMIT 1"), {"u": uid})
        db.execute(text("INSERT INTO user_activities (user_id, kind, title) VALUES (:u,'contest','AI:ON')"), {"u": uid})
        db.execute(text("INSERT INTO portfolio_exports (user_id, template_version, snapshot, data_as_of) VALUES (:u,'v1','{}','{}')"), {"u": uid})
        db.execute(text("INSERT INTO email_verifications (email, purpose, code_hash, expires_at, resend_at) "
                        "VALUES (:e,'reset_password','x', now(), now())"), {"e": EMAIL})
    r = client.request("DELETE", M, json={"password": PW})
    assert r.status_code == 204
    assert all("Max-Age=0" in c or "expires=" in c.lower() for c in r.headers.get_list("set-cookie"))
    tables = ("users", "auth_refresh_tokens", "user_events", "user_courses", "user_certs", "user_activities",
              "portfolio_exports", "email_verifications")
    left = {t: db.scalar(text(f"SELECT count(*) FROM {t}")) for t in tables}
    assert left == dict.fromkeys(tables, 0)
    assert client.get(M).status_code == 401
    assert client.post(f"{A}/login", json={"email": EMAIL, "password": PW}).status_code == 401


# ── PUT /me/password ─────────────────────────────────────

def test_change_password_old_fails_and_other_session_revoked(client, me):
    other_refresh = client.cookies.get("refresh_token")              # 다른 기기라고 치자
    r = client.put(f"{M}/password", json={"current_password": PW, "new_password": "newpass9@"})
    assert r.status_code == 204
    assert {c.split("=")[0] for c in r.headers.get_list("set-cookie")} == {"access_token", "refresh_token"}
    assert client.get(M).status_code == 200                          # 이 기기는 유지
    mine = client.cookies.get("refresh_token")
    assert refresh_with(client, other_refresh).status_code == 401    # 다른 기기는 로그아웃
    assert refresh_with(client, mine).status_code == 204
    client.cookies.clear()
    assert client.post(f"{A}/login", json={"email": EMAIL, "password": PW}).status_code == 401
    assert client.post(f"{A}/login", json={"email": EMAIL, "password": "newpass9@"}).status_code == 200


def test_change_password_wrong_current_and_weak(client, me):
    r = client.put(f"{M}/password", json={"current_password": "wrong1234!", "new_password": "newpass9@"})
    assert r.status_code == 401 and err(r)["code"] == "INVALID_CREDENTIALS"
    r = client.put(f"{M}/password", json={"current_password": PW, "new_password": "abcdefgh"})
    assert r.status_code == 400 and err(r)["code"] == "WEAK_PASSWORD"


def test_me_routes_require_login(client, db):
    for method, path, body in (("PATCH", M, {"cur_year": 1}), ("DELETE", M, {"password": PW}),
                               ("PUT", f"{M}/password", {"current_password": PW, "new_password": "newpass9@"})):
        r = client.request(method, path, json=body)
        assert r.status_code == 401 and err(r)["code"] == "UNAUTHENTICATED", path
