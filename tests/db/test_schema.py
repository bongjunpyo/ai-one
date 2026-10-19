import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError


def test_all_tables_created(engine):
    names = set(inspect(engine).get_table_names())
    assert {"schools", "departments", "curricula", "courses", "grad_rules", "certifications", "cert_aliases",
            "exam_subjects", "exam_rounds", "dept_profiles", "dept_profile_certs", "course_exam_subject_links",
            "users", "user_courses", "user_certs", "user_activities", "portfolio_exports"} <= names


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


def test_semester_must_be_1_or_2(engine):
    with pytest.raises(IntegrityError), engine.begin() as c:
        cid = _seed(c)
        c.execute(text("INSERT INTO courses (curriculum_id, course_id, name, year, semester, credits, category, "
                       "offered_semesters, teaching, ncs, field_based) "
                       "VALUES (:c, 'mjc-itc-x', 'x', 1, 3, 3, '전공', '{3}', false, false, false)"), {"c": cid})


def test_user_delete_cascades_personal_data(engine):
    with engine.begin() as c:
        _seed(c)
        uid = c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at) "
                             "VALUES ('mjc','mjc-itc','a@mjc.ac.kr',2026, now()) RETURNING user_id")).scalar()
        c.execute(text("INSERT INTO user_courses (user_id, course_id, status) VALUES (:u,'mjc-itc-x','completed')"),
                  {"u": uid})
        c.execute(text("INSERT INTO user_activities (user_id, kind, title) VALUES (:u,'contest','AI:ON')"), {"u": uid})
        c.execute(text("DELETE FROM users WHERE user_id = :u"), {"u": uid})
        left = c.execute(text("SELECT (SELECT count(*) FROM user_courses) + (SELECT count(*) FROM user_activities)"))
        assert left.scalar() == 0


def test_signup_requires_privacy_consent(engine):
    with pytest.raises(IntegrityError), engine.begin() as c:
        _seed(c)
        c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year) "
                       "VALUES ('mjc','mjc-itc','b@mjc.ac.kr',2026)"))
