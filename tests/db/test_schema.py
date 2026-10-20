import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError


def test_all_tables_created(engine):
    names = set(inspect(engine).get_table_names())
    assert {"schools", "departments", "curricula", "courses", "grad_rules", "certifications", "cert_aliases",
            "exam_subjects", "exam_rounds", "dept_profiles", "dept_profile_certs", "course_exam_subject_links",
            "users", "user_courses", "user_certs", "user_activities", "portfolio_exports",
            "email_verifications", "auth_refresh_tokens", "user_events"} <= names


def test_downgrade_then_upgrade(engine, alembic_cfg):
    command.downgrade(alembic_cfg, "base")
    assert "courses" not in inspect(engine).get_table_names()
    command.upgrade(alembic_cfg, "head")
    assert "courses" in inspect(engine).get_table_names()


def _seed(c):
    c.execute(text("INSERT INTO schools (school_id, name, school_type, email_domains, status) "
                   "VALUES ('mjc','명지전문대학','junior_college','{}','ready')"))
    c.execute(text("INSERT INTO departments (dept_id, school_id, name, program, years) "
                   "VALUES ('mjc-itc','mjc','정보통신공학과','regular',3)"))
    return c.execute(text("INSERT INTO curricula (dept_id, entry_year, source) "
                          "VALUES ('mjc-itc', 2026, '{}') RETURNING curriculum_id")).scalar()


def _user(c, email):
    return c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at, password_hash) "
                          "VALUES ('mjc','mjc-itc',:e,2026, now(), 'x') RETURNING user_id"), {"e": email}).scalar()


def test_semester_must_be_1_or_2(engine):
    with pytest.raises(IntegrityError), engine.begin() as c:
        cid = _seed(c)
        c.execute(text("INSERT INTO courses (curriculum_id, course_id, name, year, semester, credits, category, "
                       "offered_semesters, teaching, ncs, field_based) "
                       "VALUES (:c, 'mjc-itc-x', 'x', 1, 3, 3, '전공', '{3}', false, false, false)"), {"c": cid})


def test_user_delete_cascades_personal_data(engine):
    with engine.begin() as c:
        _seed(c)
        uid = _user(c, "a@mjc.ac.kr")
        c.execute(text("INSERT INTO user_courses (user_id, course_id, status) VALUES (:u,'mjc-itc-x','completed')"),
                  {"u": uid})
        c.execute(text("INSERT INTO user_activities (user_id, kind, title) VALUES (:u,'contest','AI:ON')"), {"u": uid})
        c.execute(text("DELETE FROM users WHERE user_id = :u"), {"u": uid})
        left = c.execute(text("SELECT (SELECT count(*) FROM user_courses) + (SELECT count(*) FROM user_activities)"))
        assert left.scalar() == 0


def test_signup_requires_privacy_consent(engine):
    with pytest.raises(IntegrityError), engine.begin() as c:
        _seed(c)
        # password_hash는 채우고 동의만 뺀다 → 실패 원인이 동의 누락이어야 한다 (jp 10-19)
        c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, password_hash) "
                       "VALUES ('mjc','mjc-itc','b@mjc.ac.kr',2026,'x')"))


def test_0006_tables_exist(engine):
    insp = inspect(engine)
    assert {"email_verifications", "auth_refresh_tokens", "user_events"} <= set(insp.get_table_names())
    cols = {c["name"]: c for c in insp.get_columns("users")}
    assert cols["password_hash"]["nullable"] is False
    assert {"failed_logins", "locked_until"} <= set(cols)
    assert "ix_user_events_period" in {i["name"] for i in insp.get_indexes("user_events")}


def test_signup_requires_password_hash(engine):
    with pytest.raises(IntegrityError), engine.begin() as c:
        _seed(c)
        c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at) "
                       "VALUES ('mjc','mjc-itc','c@mjc.ac.kr',2026, now())"))


def test_user_events_rejects_cert_id_on_project(engine):
    with engine.begin() as c:
        _seed(c)
        c.execute(text("INSERT INTO certifications (cert_id, name, kind, source) "
                       "VALUES ('qnet-2290','정보처리기사','exam','qnet')"))
        uid = _user(c, "d@mjc.ac.kr")
    with pytest.raises(IntegrityError), engine.begin() as c:
        c.execute(text("INSERT INTO user_events (user_id, kind, title, cert_id, key_date) "
                       "VALUES (:u,'project','캡스톤','qnet-2290','2026-11-30')"), {"u": uid})


def test_user_events_requires_period_or_key_date(engine):
    with engine.begin() as c:
        _seed(c)
        uid = _user(c, "e@mjc.ac.kr")
    with pytest.raises(IntegrityError), engine.begin() as c:
        c.execute(text("INSERT INTO user_events (user_id, kind, title) VALUES (:u,'project','캡스톤')"), {"u": uid})
    with engine.begin() as c:   # 기간만 있어도 된다
        c.execute(text("INSERT INTO user_events (user_id, kind, title, period) "
                       "VALUES (:u,'project','캡스톤', daterange('2026-11-01','2026-12-01'))"), {"u": uid})


def test_user_delete_cascades_auth_and_events(engine):
    with engine.begin() as c:
        _seed(c)
        uid = _user(c, "f@mjc.ac.kr")
        c.execute(text("INSERT INTO auth_refresh_tokens (user_id, token_hash, expires_at) "
                       "VALUES (:u,'h1', now() + interval '14 days')"), {"u": uid})
        c.execute(text("INSERT INTO user_events (user_id, kind, title, key_date) "
                       "VALUES (:u,'project','캡스톤','2026-11-30')"), {"u": uid})
        c.execute(text("DELETE FROM users WHERE user_id = :u"), {"u": uid})
        left = c.execute(text("SELECT (SELECT count(*) FROM auth_refresh_tokens) + (SELECT count(*) FROM user_events)"))
        assert left.scalar() == 0


def test_round_reload_keeps_event_key_date(engine):
    """회차가 지워져도 일정은 남고 round_id만 NULL (재적재 대비)."""
    with engine.begin() as c:
        _seed(c)
        c.execute(text("INSERT INTO certifications (cert_id, name, kind, source) "
                       "VALUES ('qnet-2290','정보처리기사','exam','qnet')"))
        rid = c.execute(text("INSERT INTO exam_rounds (cert_id, impl_year, impl_seq, source, round_key) "
                             "VALUES ('qnet-2290', 2026, 4, 'qnet_api', 'k1') RETURNING round_id")).scalar()
        uid = _user(c, "g@mjc.ac.kr")
        c.execute(text("INSERT INTO user_events (user_id, kind, title, cert_id, round_id, round_phase, key_date) "
                       "VALUES (:u,'cert','정처기 필기','qnet-2290',:r,'written','2026-11-14')"), {"u": uid, "r": rid})
        c.execute(text("DELETE FROM exam_rounds WHERE round_id = :r"), {"r": rid})
        row = c.execute(text("SELECT round_id, key_date FROM user_events")).one()
        assert row.round_id is None and str(row.key_date) == "2026-11-14"
