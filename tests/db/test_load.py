"""실제 data/ 파일 전체를 테스트 DB에 적재해 검증한다."""
from sqlalchemy import text

from pipeline.load import load_all


def _count(c, table):
    return c.execute(text(f"SELECT count(*) FROM {table}")).scalar()


def test_counts_match_files(engine):
    stats = load_all(engine)
    with engine.connect() as c:
        assert _count(c, "courses") == stats["courses"] == 3715
        assert _count(c, "curricula") == 192
        assert _count(c, "dept_profiles") == 38
        assert _count(c, "certifications") == stats["certifications"]


def test_reload_is_idempotent(engine):
    load_all(engine)
    with engine.connect() as c:
        before = {t: _count(c, t) for t in ("courses", "exam_rounds", "exam_subjects", "dept_profile_certs")}
    load_all(engine)
    with engine.connect() as c:
        assert {t: _count(c, t) for t in before} == before


def test_reload_keeps_user_data(engine):
    load_all(engine)
    with engine.begin() as c:
        rid = c.execute(text("SELECT round_id FROM exam_rounds WHERE cert_id='qnet-2290' LIMIT 1")).scalar()
        uid = c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at) "
                             "VALUES ('mjc','mjc-itc','t@mjc.ac.kr',2026, now()) RETURNING user_id")).scalar()
        c.execute(text("INSERT INTO user_certs (user_id, cert_id, status, target_round_id) "
                       "VALUES (:u,'qnet-2290','preparing',:r)"), {"u": uid, "r": rid})
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT target_round_id FROM user_certs")).scalar() == rid


def test_dept_profile_links_and_cert_resolution(engine):
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT profile_code FROM departments WHERE dept_id='mjc-adv-itc'")).scalar() == "A08"
        certs = set(c.execute(text("SELECT cert_id FROM dept_profile_certs WHERE code='A08' AND cert_id IS NOT NULL")).scalars())
        assert "qnet-2290" in certs                    # '정보처리 산업기사'


def test_exam_subjects_and_rounds_for_info_processing(engine):
    load_all(engine)
    with engine.connect() as c:
        subj = c.execute(text("SELECT name FROM exam_subjects WHERE cert_id='qnet-2290' AND phase='written' "
                              "ORDER BY ord")).scalars().all()
        assert subj == ["정보시스템 기반 기술", "프로그래밍언어 활용", "데이터베이스 활용"]
        n = c.execute(text("SELECT count(*) FROM exam_rounds WHERE cert_id='qnet-2290' AND impl_year=2026 "
                           "AND written_reg IS NOT NULL")).scalar()
        assert n == 6


def test_key_query_course_to_next_round(engine):
    """대표 질의: 정보통신 2026 교육과정 2학년 과목 수 + 정보처리산업기사 기준일 이후 첫 필기 접수 마감."""
    load_all(engine)
    with engine.connect() as c:
        n = c.execute(text("""
            SELECT count(*) FROM courses co JOIN curricula cu USING (curriculum_id)
            WHERE cu.dept_id='mjc-itc' AND cu.entry_year=2026 AND co.year=2""")).scalar()
        assert n > 0
        close = c.execute(text("""
            SELECT min(upper(written_reg) - 1) FROM exam_rounds
            WHERE cert_id='qnet-2290' AND lower(written_exam) >= DATE '2026-04-01'""")).scalar()
        assert str(close) == "2026-04-23"


def test_course_subject_links_loaded(engine):
    stats = load_all(engine)
    assert stats["course_subject_links"] > 0
    with engine.connect() as c:
        row = c.execute(text("""
            SELECT s.name, l.strength, l.confidence FROM course_exam_subject_links l
            JOIN exam_subjects s USING (subject_id)
            WHERE l.course_id='mjc-itc-운영체제' AND s.cert_id='qnet-2290'""")).one()
        assert tuple(row) == ("정보시스템 기반 기술", "core", "estimated")


def test_reload_keeps_human_confirmed_links(engine):
    load_all(engine)
    with engine.begin() as c:
        sid = c.execute(text("SELECT subject_id FROM exam_subjects WHERE cert_id='qnet-2290' AND phase='written' AND ord=1")).scalar()
        c.execute(text("INSERT INTO course_exam_subject_links (course_id, subject_id, strength, basis, evidence, confidence) "
                       "VALUES ('mjc-itc-캡스톤디자인', :s, 'support', 'human', '{}', 'confirmed')"), {"s": sid})
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM course_exam_subject_links WHERE basis='human'")).scalar() == 1


def test_engine_query_courses_helping_cert(engine):
    """대표 질의: 정보통신 2026 입학 2학년 과목 중 정보처리산업기사 필기에 '핵심'으로 도움 되는 것."""
    load_all(engine)
    with engine.connect() as c:
        rows = c.execute(text("""
            SELECT co.semester, co.name, s.name FROM courses co
            JOIN curricula cu USING (curriculum_id)
            JOIN course_exam_subject_links l ON l.course_id = co.course_id
            JOIN exam_subjects s ON s.subject_id = l.subject_id
            WHERE cu.dept_id='mjc-itc' AND cu.entry_year=2026 AND co.year=2
              AND s.cert_id='qnet-2290' AND s.phase='written' AND l.strength='core'
            ORDER BY co.semester, co.name""")).all()
        assert (1, "운영체제", "정보시스템 기반 기술") in [tuple(r) for r in rows]
        assert (1, "데이터베이스", "데이터베이스 활용") in [tuple(r) for r in rows]


def test_course_descriptions_loaded(engine):
    load_all(engine)
    with engine.connect() as c:
        n = c.execute(text("SELECT count(DISTINCT course_id) FROM courses WHERE description IS NOT NULL")).scalar()
        assert n > 400
        d = c.execute(text("SELECT description FROM courses WHERE course_id='mjc-cse-운영체제' AND description IS NOT NULL LIMIT 1")).scalar()
        assert d


def test_ncs_evidence_loaded(engine):
    """정보처리산업기사는 과정평가형 → NCS 교차 확인 근거가 evidence에 실린다."""
    load_all(engine)
    with engine.connect() as c:
        ev = c.execute(text("""
            SELECT l.evidence FROM course_exam_subject_links l JOIN exam_subjects s USING (subject_id)
            WHERE l.course_id='mjc-itc-운영체제' AND s.cert_id='qnet-2290' AND s.phase='written' AND s.ord=1""")).scalar()
        assert ev["ncs"]["talent_mapped"] is True and ev["ncs"]["subclass"]
