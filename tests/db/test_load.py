"""실제 data/ 파일 전체를 테스트 DB에 적재해 검증한다."""
from datetime import date

from sqlalchemy import text

from pipeline.load import load_all


def _count(c, table):
    return c.execute(text(f"SELECT count(*) FROM {table}")).scalar()


def test_counts_match_files(engine):
    stats = load_all(engine)
    with engine.connect() as c:
        assert stats["courses"] == 3320                                # 교과과정표 과목. 자유전공 3개(8과목)·계약학과 7개(387과목) 제외
        # 지정 교양필수(인성채플 · 성경과삶)는 이제 교양 교육과정표(DATA-05)에서 들어와 따로 넣을 것이 없다
        assert stats["required_courses"] == 0
        assert stats["schedule_items"] == 51                         # 학사일정 2026-1 · 2026-2 (DATA-02). 공지 본문 파일은 Git 밖
        assert _count(c, "courses") == (stats["courses"] + stats["liberal_courses"] + stats["required_courses"]
                                        + stats["open_courses"])
        assert stats["open_courses"] == 1000                           # 23과목 — 통합전공교과 16(전체 13 · 학과 전용 3) + 연극영상학과 일반선택 7, 2026 재학 일반 교육과정 75
        assert _count(c, "curricula") == 170
        assert _count(c, "dept_profiles") == 31
        assert _count(c, "certifications") == stats["certifications"]


def test_required_courses_added_unscheduled(engine):
    """결정 13 · #71 jp 답 — 명지 졸업요건의 지정 교양필수는 학기 미정 교양 과목. 11-04부터 교양 교육과정표(DATA-05)에서 들어온다
    (같은 course_id라 예전 이수 기록이 그대로 이어진다). 전공심화 교양표에도 있어 전공심화 교육과정에도 들어간다 —
    졸업요건 판정은 여전히 일반 과정만(BE-09)."""
    load_all(engine)
    with engine.connect() as c:
        rows = c.execute(text("SELECT co.course_id, co.year, co.semester, co.category, co.credits FROM courses co "
                              "JOIN curricula k USING (curriculum_id) WHERE k.dept_id='mjc-itc' AND k.entry_year=2026 "
                              "AND co.name IN ('인성채플','성경과삶') ORDER BY co.course_id")).all()
        assert rows == [("mjc-itc-성경과삶", None, None, "교양", 2), ("mjc-itc-인성채플", None, None, "교양", 1)]
        # 일반 교육과정 100개 모두에 두 과목이 한 번씩
        assert c.execute(text("SELECT count(*) FROM courses co JOIN curricula k USING (curriculum_id) "
                              "JOIN departments d USING (dept_id) WHERE d.program='regular' "
                              "AND co.name IN ('인성채플','성경과삶')")).scalar() == 200


def test_liberal_courses_loaded(engine):
    """교양 교육과정표(DATA-05) — 공통 교양은 재학 중에 열린 학년도의 것을 학기 미정으로, 학과 교양은 그 학년 · 학기에."""
    stats = load_all(engine)
    with engine.connect() as c:
        def courses(dept, entry, where="TRUE"):
            return {r[0]: r[1:] for r in c.execute(text(
                "SELECT co.name, co.year, co.semester, co.category, co.credits, co.competencies, co.description "
                "FROM courses co JOIN curricula k USING (curriculum_id) "
                f"WHERE k.dept_id=:d AND k.entry_year=:e AND co.category='교양' AND {where}"), {"d": dept, "e": entry})}
        itc26 = courses("mjc-itc", 2026)
        year, sem, cat, credits, comp, desc = itc26["의사소통능력"]
        assert (year, sem, cat, credits) == (None, None, "교양", 2)
        assert comp["year"] == 2026 and comp["basic_skills"] == ["의사소통능력"] and comp["core"] == ["소통과협력"]
        assert desc.startswith("업무를 수행함에")
        assert itc26["IT의사소통능력"][:2] == (1, 1)                     # 2026 표 정보통신공학과 1학년 1학기
        assert "논리적글쓰기" not in itc26                               # 2025 표에만 — 2026 입학생은 들을 수 없다
        assert "논리적글쓰기" in courses("mjc-itc", 2024)                 # 2024 ~ 2026 재학
        assert stats["liberal_courses"] == _liberal_rows(c)
    assert stats["liberal_skipped_same_name"] > 0                       # 학과 교육과정에 같은 이름 과목이 이미 있으면 그것을 둔다


def _liberal_rows(c):
    return c.execute(text("SELECT count(*) FROM courses WHERE liberal IS NOT NULL")).scalar()



def test_liberal_unscheduled_without_exchange_or_other_program_courses(engine):
    """C43 — 학점교류(2025 표, 다른 대학 개설)와 다른 과정 학생만 듣는 교양(컴퓨터활용기초)은 넣지 않는다.
    교양표에서 온 교양에는 liberal {mandatory, remote, note}, 학과 교과과정표 과목은 null."""
    load_all(engine)
    with engine.connect() as c:
        def unscheduled(dept, entry):
            return {r[0]: r[1] for r in c.execute(text(
                "SELECT co.name, co.liberal FROM courses co JOIN curricula k USING (curriculum_id) "
                "WHERE k.dept_id=:d AND k.entry_year=:e AND co.category='교양' AND co.year IS NULL"), {"d": dept, "e": entry})}
        itc24, itc26 = unscheduled("mjc-itc", 2024), unscheduled("mjc-itc", 2026)
        # 11-09 조사: 114 → 101 · 75 → 74. 11-16: 2024 입학에 2024년에만 열린 교양 15과목(교양 시간표) → 116
        assert (len(itc24), len(itc26), len(unscheduled("mjc-itc", 2025))) == (116, 74, 101)
        assert itc24["건축과철학1"] == {"mandatory": False, "remote": True,
                                    "note": "2024학년도 개설 과목 — 학점은 공개 자료에 없음"}
        assert itc24["실용중국어"]["note"].startswith("2024학년도 1학기 개설 — 미래융합학부만")
        assert "메타버스와미래사회" in itc24 and "메타버스와미래사회" not in itc26
        assert itc26["디자인과생활"]["note"].startswith("서울지역 전문대학 간 학점교류")
        assert "미술사" not in itc24 and "테마중국어" in itc24                # 2025 학점교류 · 2026은 본과정 공통 교양
        assert "컴퓨터활용기초" not in itc26
        assert itc26["성경과삶"] == {"mandatory": True, "remote": True, "note": None}
        assert itc26["인성채플"] == {"mandatory": True, "remote": False, "note": None}
        assert itc26["TOPIK한국어활용"] == {"mandatory": False, "remote": False, "note": "외국인 전용"}
        assert itc26["생활영어"]["note"].startswith("2026학년도 1 · 2학기 폐강")
        assert c.execute(text("SELECT co.liberal FROM courses co JOIN curricula k USING (curriculum_id) "
                              "WHERE k.dept_id='mjc-itc' AND k.entry_year=2026 AND co.name='C언어I'")).scalar() is None

def test_open_courses_and_table_fixes_loaded(engine):
    """11-15 검증 — 통합전공교과(공개 표에 없음, jp 수강신청내역서 확인)는 일반선택 · 학기 미정으로.
    교양건축 2과목은 1학점(2025 변경표 합계 칸 오기), 중국미디어콘텐츠는 한 과목."""
    load_all(engine)
    with engine.connect() as c:
        def rows(dept, entry, where):
            got = c.execute(text("SELECT co.name, co.credits, co.year, co.semester FROM courses co JOIN curricula k "
                                  f"USING (curriculum_id) WHERE k.dept_id=:d AND k.entry_year=:e AND {where}"),
                             {"d": dept, "e": entry}).all()
            return sorted(tuple(r) for r in got)
        opens = rows("mjc-itc", 2026, "co.category='일반선택'")
        assert [tuple(r) for r in opens] == [
            ("AI공학캡스톤디자인", 2, None, None), ("AI기반창업아이디어보호", 2, None, None), ("AI융합캡스톤디자인", 2, None, None),
            ("AI창의캡스톤디자인", 2, None, None), ("AI프로그래밍기초", 3, None, None), ("AI활용앱개발", 2, None, None),
            ("AI활용웹개발", 1, None, None), ("Ai와마케팅커뮤니케이션", 3, None, None), ("디자인씽킹", 2, None, None),
            ("딥러닝", 3, None, None), ("진로설정동행세미나", 1, None, None), ("창업캡스톤디자인2", 3, None, None),
            ("퍼스널컬러와AI활용스타일링", 3, None, None)]
        assert len(rows("mjc-itc", 2024, "co.category='일반선택'")) == 13      # 3년제 — 2026 재학
        # 11-17 수강신청 시스템 전체조회 — 학과 전용은 그 학과에만, 이름만 바뀐 과목 · 이미 전공인 과목은 겹쳐 넣지 않는다
        acting = {r[0] for r in rows("mjc-acting", 2026, "co.category='일반선택'")}
        assert {"공연창작융합캡스톤디자인실습Ⅱ", "공연창작융합캡스톤디자인실습Ⅳ"} <= acting and len(acting) == 22
        assert {"발성과발음II", "연극개론II", "영상예술개론Ⅱ", "극장일반상식II", "세계연극사II", "영상제작실습II",
                "영화제작실습II"} <= acting                                 # 교과과정표에 없는 연극영상학과 일반선택 7 (11-22)
        assert "발성과발음II" not in {r[0] for r in rows("mjc-itc", 2026, "co.category='일반선택'")}
        assert "AI지능형설계제작실습" in {r[0] for r in rows("mjc-mee", 2026, "co.category='일반선택'")}
        assert "AI지능형설계제작실습" not in {r[0] for r in rows("mjc-mee", 2025, "co.category='일반선택'")}   # 지능형설계제작실습(2-2)
        assert "딥러닝" not in {r[0] for r in rows("mjc-cee", 2025, "co.category='일반선택'")}                  # 이미 전공 과목
        assert rows("mjc-sls", 2024, "co.category='일반선택'") == []            # 2년제 2024 입학 — 2026 재학 아님
        assert rows("mjc-adv-itc", 2026, "co.category='일반선택'") == []
        assert [tuple(r)[:2] for r in rows("mjc-sls", 2024, "co.name LIKE '교양건축과%'")] == [
            ("교양건축과문화", 1), ("교양건축과안목", 1)]
        assert [tuple(r) for r in rows("mjc-china", 2025, "co.name LIKE '중국미디어%'")] == [
            ("중국미디어콘텐츠를통한협업능력", 2, 2, 1)]


def test_grad_rules_by_program_from_school_principle(engine):
    """11-02 학교 「2025 · 2026학년도 졸업사정 원칙」 — 일반 2 · 3년제 + 전공심화 1 · 2년제, 2022 입학부터.
    파일에서 사라진 규칙(옛 2026 시작 행)은 다시 적재할 때 지운다 — 남으면 2026 입학생에게 옛 규칙이 붙는다."""
    load_all(engine)
    with engine.begin() as c:
        c.execute(text("INSERT INTO grad_rules (school_id, program, years, entry_year_from, judged, source, checked_at) "
                       "VALUES ('mjc', 'regular', 3, 2026, '{}', 'stale', '2026-10-05')"))
    stats = load_all(engine)
    with engine.connect() as c:
        rows = c.execute(text("SELECT program, years, entry_year_from, entry_year_to, major_min, liberal_min, judged "
                              "FROM grad_rules WHERE school_id='mjc' ORDER BY program DESC, years, entry_year_from")).all()
    # 교양 학점은 교양 교육과정표가 있는 2025 입학부터 판정(C42) — 일반 과정 규칙을 입학년도로 둘로 나눈다
    old = ["major_min", "liberal_required_min", "min_semesters"]
    new = ["major_min", "liberal_min", "liberal_required_min", "min_semesters"]
    assert [tuple(r) for r in rows] == [
        ("regular", 2, 2022, 2024, 45, None, old), ("regular", 2, 2025, None, 45, 6, new),
        ("regular", 3, 2022, 2024, 66, None, old), ("regular", 3, 2025, None, 66, 10, new),
        ("advanced", 1, 2022, None, 18, None, ["major_min"]), ("advanced", 2, 2022, None, 42, None, ["major_min"])]
    assert stats["stale_grad_rules_removed"] == 1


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
        uid = c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at, "
                             "password_hash) VALUES ('mjc','mjc-itc','t@mjc.ac.kr',2026, now(), 'x') "
                             "RETURNING user_id")).scalar()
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
        rows = c.execute(text("SELECT impl_seq, written_reg_extra IS NOT NULL FROM exam_rounds "
                              "WHERE cert_id='qnet-2290' AND impl_year=2026 ORDER BY impl_seq")).all()
        assert [tuple(r) for r in rows] == [(1, True), (2, True), (3, True)]   # 회차당 한 행 + 빈자리 추가접수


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
        # 규칙도 만드는 쌍(운영체제 → 정보시스템 기반 기술, 규칙은 핵심)을 사람이 '보조'로 확정 → 사람 판정이 이긴다
        c.execute(text("UPDATE course_exam_subject_links SET strength='support', basis='human', evidence='{}', "
                       "confidence='confirmed' WHERE course_id='mjc-itc-운영체제' AND subject_id=:s"), {"s": sid})
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM course_exam_subject_links WHERE basis='human'")).scalar() == 2
        row = c.execute(text("SELECT strength, basis, confidence FROM course_exam_subject_links "
                             "WHERE course_id='mjc-itc-운영체제' AND subject_id=:s"), {"s": sid}).one()
        assert tuple(row) == ("support", "human", "confirmed")


def test_reload_replaces_every_rule_link(engine):
    """규칙 연결은 basis 종류와 상관없이 매번 파일 그대로: 파일에 없는 것은 지우고, 근거는 새로 쓴다."""
    load_all(engine)
    with engine.begin() as c:
        sid = c.execute(text("SELECT subject_id FROM exam_subjects WHERE cert_id='qnet-2290' AND phase='written' AND ord=1")).scalar()
        c.execute(text("INSERT INTO course_exam_subject_links (course_id, subject_id, strength, basis, evidence, confidence) "
                       "VALUES ('mjc-itc-캡스톤디자인', :s, 'support', 'criteria_term', '{}', 'estimated')"), {"s": sid})
        c.execute(text("UPDATE course_exam_subject_links SET evidence='{}' WHERE basis <> 'human'"))
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM course_exam_subject_links WHERE course_id='mjc-itc-캡스톤디자인'")).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM course_exam_subject_links WHERE evidence = '{}'::jsonb")).scalar() == 0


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
        assert n > 350                                  # 계약학과 제외 후 374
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


def test_reload_prunes_reference_rows_gone_from_files(engine):
    """파일에서 사라진 시험과목·회차는 지운다. 사람 확인 연결이 걸린 시험과목만 남기고 보고한다."""
    load_all(engine)
    with engine.begin() as c:
        c.execute(text("INSERT INTO exam_subjects (cert_id, phase, ord, name, source) "
                       "VALUES ('qnet-2290','written',9,'옛 과목','x'), ('qnet-2290','written',8,'사람 확인 과목','x')"))
        keep = c.execute(text("SELECT subject_id FROM exam_subjects WHERE cert_id='qnet-2290' AND ord=8")).scalar()
        c.execute(text("INSERT INTO course_exam_subject_links (course_id, subject_id, strength, basis, evidence, confidence) "
                       "VALUES ('mjc-itc-운영체제', :s, 'support', 'human', '{}', 'confirmed')"), {"s": keep})
        c.execute(text("INSERT INTO exam_rounds (cert_id, qualgb, impl_year, impl_seq, source, round_key) "
                       "VALUES ('qnet-2290','T',2026,99,'qnet_api','stale-key')"))
    stats = load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM exam_subjects WHERE cert_id='qnet-2290' AND ord=9")).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM exam_subjects WHERE subject_id=:s"), {"s": keep}).scalar() == 1
        assert c.execute(text("SELECT count(*) FROM exam_rounds WHERE round_key='stale-key'")).scalar() == 0
    assert stats["stale_subjects_kept_for_human_links"] == 1


def test_cert_rounds_unique_per_cert_and_seq(engine):
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("""SELECT count(*) FROM (SELECT 1 FROM exam_rounds WHERE cert_id IS NOT NULL
                                 GROUP BY cert_id, qualgb, impl_year, impl_seq, description HAVING count(*) > 1) d""")).scalar() == 0


def test_rounds_beyond_qnet_loaded_with_their_source(engine):
    """토익 · 데이터자격검정 회차(명세 listCertRounds, 10-29). 필기 · 실기 구분 없는 시험은 written_* 만."""
    load_all(engine)
    with engine.connect() as c:
        src = dict(c.execute(text("SELECT cert_id, min(source) FROM exam_rounds "
                                  "WHERE cert_id IN ('lang-toeic','kdata-adsp','kdata-adp') GROUP BY cert_id")).all())
        assert src == {"lang-toeic": "toeic_page", "kdata-adsp": "kdata_file", "kdata-adp": "kdata_file"}
        adsp = c.execute(text("SELECT impl_seq, written_exam IS NOT NULL, practical_reg IS NULL FROM exam_rounds "
                              "WHERE cert_id='kdata-adsp' AND impl_year=2026 ORDER BY impl_seq")).all()
        assert [tuple(r) for r in adsp] == [(48, True, True), (49, True, True), (50, True, True), (51, True, True)]
        adp = c.execute(text("SELECT impl_seq FROM exam_rounds WHERE cert_id='kdata-adp' AND impl_year=2026 "
                             "AND written_exam IS NOT NULL AND practical_exam IS NOT NULL ORDER BY impl_seq")).scalars()
        assert list(adp) == [36, 37]                 # 필기 · 실기 두 행 → 한 회차
        toeic = c.execute(text("SELECT written_reg_extra IS NOT NULL, written_pass FROM exam_rounds "
                               "WHERE cert_id='lang-toeic' AND impl_seq=581")).one()
        assert tuple(toeic) == (True, date(2026, 11, 10))   # 특별추가 → written_reg_extra, 성적발표 → written_pass


def test_moel_plan_rounds_loaded(engine):
    """고용노동부 검정시행계획 회차(명세 listCertRounds, 10-30) — KCA · 대한상의 · 수시검정. 실기 미공고 수시검정은 practical_* NULL."""
    stats = load_all(engine)
    with engine.connect() as c:
        rows = {tuple(r) for r in c.execute(text("SELECT cert_id, impl_seq, practical_reg IS NULL FROM exam_rounds "
                                                  "WHERE source='moel_plan'"))}
    assert stats["exam_rounds_by_source"]["moel_plan"] == len(rows) == 15
    assert {("qnet-9772", 2, True), ("kca-infosec-industrial", 4, False), ("korcham-ecommerce", 1, False)} <= rows


def test_moel_plan_skips_cert_year_that_qnet_has(engine, monkeypatch):
    """같은 자격 · 연도에 Q-Net 회차가 생기면 검정시행계획 회차는 넣지 않고, 전에 넣은 것은 지운다(Q-Net이 정본 · 중복 방지)."""
    import pipeline.load as L
    load_all(engine)
    real = L._json

    def with_qnet_9772(p):
        d = real(p)
        if p.name == "qnet_schedule_2026_by_cert.json":
            d = {**d, "qnet-9772": [{"impl_year": 2026, "impl_seq": 2, "qualgb": "T",
                                     "description": "국가기술자격 수시검정 (2026년도 제2회)",
                                     "written_reg": ["2026-11-02", "2026-11-05"], "written_exam": ["2026-11-21", "2026-11-21"],
                                     "written_pass": "2026-12-02", "practical_reg": None, "practical_exam": None,
                                     "practical_pass": None}]}
        return d

    monkeypatch.setattr(L, "_json", with_qnet_9772)
    load_all(engine)
    with engine.connect() as c:
        src = c.execute(text("SELECT source FROM exam_rounds WHERE cert_id='qnet-9772'")).scalars().all()
        assert src == ["qnet_api"]
        assert c.execute(text("SELECT count(*) FROM exam_rounds WHERE source='moel_plan'")).scalar() == 14


def test_reload_prunes_stale_rounds_of_each_source(engine):
    """출처마다 파일에 없는 회차를 지운다 — 다른 출처 회차는 건드리지 않는다."""
    load_all(engine)
    with engine.begin() as c:
        c.execute(text("INSERT INTO exam_rounds (cert_id, impl_year, impl_seq, source, round_key) VALUES "
                       "('kdata-adsp',2026,99,'kdata_file','stale-kdata'), ('lang-toeic',2026,999,'toeic_page','stale-toeic')"))
        before = c.execute(text("SELECT count(*) FROM exam_rounds WHERE source='qnet_api'")).scalar()
    stats = load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM exam_rounds WHERE round_key LIKE 'stale-%'")).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM exam_rounds WHERE source='qnet_api'")).scalar() == before
    assert stats["stale_rounds_removed"] == 2


def test_school_email_domain_loaded(engine):
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT email_domains FROM schools WHERE school_id='mjc'")).scalar() == ["mjc.ac.kr"]


def test_excluded_free_major_departments_not_loaded(engine):
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM departments WHERE dept_id LIKE 'mjc-free%'")).scalar() == 0


def test_reload_removes_departments_gone_from_files(engine):
    """파일에서 사라진 학과(제외·이름 변경)는 교육과정·과목·규칙 연결과 함께 지운다. 가입한 학생이 있으면 남기고 보고한다."""
    load_all(engine)
    with engine.begin() as c:
        for d in ("mjc-gone", "mjc-kept"):
            c.execute(text("INSERT INTO departments (dept_id, school_id, name, program, years) "
                           "VALUES (:d, 'mjc', :n, 'regular', 2)"), {"d": d, "n": f"{d} 학과"})
            c.execute(text("INSERT INTO curricula (dept_id, entry_year, source) VALUES (:d, 2026, '{}')"), {"d": d})
            c.execute(text("INSERT INTO courses (curriculum_id, course_id, name, year, semester, credits, category) "
                           "SELECT curriculum_id, :cid, 'x', 1, 1, 3, '전공' FROM curricula WHERE dept_id=:d"),
                      {"d": d, "cid": f"{d}-x"})
        sid = c.execute(text("SELECT subject_id FROM exam_subjects WHERE cert_id='qnet-2290' LIMIT 1")).scalar()
        c.execute(text("INSERT INTO course_exam_subject_links (course_id, subject_id, strength, basis, evidence, confidence) "
                       "VALUES ('mjc-gone-x', :s, 'support', 'keyword_auto', '{}', 'estimated')"), {"s": sid})
        c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at, password_hash) "
                       "VALUES ('mjc', 'mjc-kept', 'a@mjc.ac.kr', 2026, now(), 'x')"))
    stats = load_all(engine)
    with engine.connect() as c:
        left = {r[0] for r in c.execute(text("SELECT dept_id FROM departments WHERE dept_id IN ('mjc-gone','mjc-kept')"))}
        assert left == {"mjc-kept"}
        assert c.execute(text("SELECT count(*) FROM curricula WHERE dept_id='mjc-gone'")).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM courses WHERE course_id='mjc-gone-x'")).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM course_exam_subject_links WHERE course_id='mjc-gone-x'")).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM users WHERE dept_id='mjc-kept'")).scalar() == 1
    assert stats["stale_depts_removed"] == 1 and stats["stale_depts_kept_for_users"] == 1


def test_reload_removes_courses_gone_from_files(engine):
    """파일에서 사라진 과목(교양표에서 뺀 학점교류 · 컴퓨터활용기초 등)은 지운다 (C43).
    학생이 체크했거나 사람 확인 연결이 걸린 과목은 남기고 보고한다."""
    load_all(engine)
    with engine.begin() as c:
        cid = c.execute(text("SELECT curriculum_id FROM curricula WHERE dept_id='mjc-itc' AND entry_year=2026")).scalar()
        for x in ("gone", "checked", "human"):
            c.execute(text("INSERT INTO courses (curriculum_id, course_id, name, year, semester, credits, category) "
                           "VALUES (:c, :i, :n, NULL, NULL, 2, '교양')"), {"c": cid, "i": f"mjc-itc-old-{x}", "n": x})
        uid = c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at, "
                             "password_hash) VALUES ('mjc','mjc-itc','t@mjc.ac.kr',2026, now(), 'x') "
                             "RETURNING user_id")).scalar()
        c.execute(text("INSERT INTO user_courses (user_id, course_id, status) VALUES (:u, 'mjc-itc-old-checked', "
                       "'completed')"), {"u": uid})
        sid = c.execute(text("SELECT subject_id FROM exam_subjects WHERE cert_id='qnet-2290' LIMIT 1")).scalar()
        c.execute(text("INSERT INTO course_exam_subject_links (course_id, subject_id, strength, basis, evidence, "
                       "confidence) VALUES ('mjc-itc-old-human', :s, 'support', 'human', '{}', 'confirmed')"),
                  {"s": sid})
    stats = load_all(engine)
    with engine.connect() as c:
        left = {r[0] for r in c.execute(text("SELECT course_id FROM courses WHERE course_id LIKE 'mjc-itc-old-%'"))}
        assert left == {"mjc-itc-old-checked", "mjc-itc-old-human"}
    assert stats["stale_courses_removed"] == 1 and stats["stale_courses_kept"] == 2


def test_cert_ladders_loaded(engine):
    """같은 직무의 기능사 → 산업기사 → 기사가 ladder_key로 묶여 조회된다."""
    stats = load_all(engine)
    with engine.connect() as c:
        rows = c.execute(text("SELECT name, grade FROM certifications WHERE ladder_key='정보처리' "
                              "ORDER BY CASE grade WHEN '기능사' THEN 1 WHEN '산업기사' THEN 2 ELSE 3 END")).all()
        assert rows == [("프로그래밍기능사", "기능사"), ("정보처리산업기사", "산업기사"), ("정보처리기사", "기사")]
        # 사다리가 아닌 것: 단계가 하나뿐(정보통신산업기사 — 정보통신기사는 사전에 없음)
        kca = c.execute(text("SELECT grade, ladder_key FROM certifications WHERE cert_id='kca-infocomm-industrial'")).one()
        assert kca == ("산업기사", None)
        # 한 사다리에 같은 등급이 둘 있으면 안 된다
        assert c.execute(text("SELECT count(*) FROM (SELECT ladder_key, grade FROM certifications "
                              "WHERE ladder_key IS NOT NULL GROUP BY 1,2 HAVING count(*) > 1) t")).scalar() == 0
    assert stats["cert_ladders"] >= 90


def test_grade_eligibility_loaded_for_every_cert_grade(engine):
    """등급별 응시 조건(Q-Net 원문)이 적재되고, 사전의 모든 등급이 짝을 갖는다."""
    stats = load_all(engine)
    with engine.connect() as c:
        row = {r.grade: r for r in c.execute(text("SELECT * FROM grade_eligibility"))}
        assert set(row) == {"기능사", "산업기사", "기사", "기능장", "기술사", "서비스"}
        assert row["기능사"].unrestricted is True and row["기능사"].paths == []
        assert len(row["산업기사"].paths) == 8 and len(row["기사"].paths) == 10
        assert row["기사"].paths[0]["kind"] == "experience" and row["기사"].paths[3]["judgeable"] is True
        assert row["산업기사"].summary.startswith("관련학과의 전문대학") and len(row["산업기사"].definitions) == 5
        assert [d["term"] for d in row["산업기사"].definitions] == ["졸업자등", "졸업예정자", None, "이수자", "이수예정자"]
        assert all(set(d) == {"term", "text"} for d in row["기사"].definitions)       # 명세 Eligibility.definitions
        assert row["서비스"].text and row["서비스"].paths == []                   # 종목별 표라 본문만
        assert str(row["산업기사"].checked_at) == "2026-10-19" and len(row["산업기사"].source_sha256) == 64
        no_rule = c.execute(text("SELECT DISTINCT grade FROM certifications WHERE grade IS NOT NULL AND grade NOT IN "
                                 "(SELECT grade FROM grade_eligibility)")).scalars().all()
        assert no_rule == []
    assert stats["grade_eligibility"] == 6


def test_excluded_contract_departments_and_pages_not_loaded(engine):
    load_all(engine)
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM departments WHERE program='contract'")).scalar() == 0
        assert c.execute(text("SELECT count(*) FROM dept_profiles WHERE code LIKE 'F%'")).scalar() == 0


def test_reload_removes_profile_pages_gone_from_files_unless_a_kept_department_uses_them(engine):
    load_all(engine)
    with engine.begin() as c:
        for code in ("Z98", "Z99"):
            c.execute(text("INSERT INTO dept_profiles (school_id, code, dept_name, url) VALUES ('mjc', :c, :n, 'u')"),
                      {"c": code, "n": f"{code} 학과"})
        c.execute(text("INSERT INTO departments (dept_id, school_id, name, program, years, profile_code) "
                       "VALUES ('mjc-kept2', 'mjc', 'x', 'regular', 2, 'Z98')"))
        c.execute(text("INSERT INTO users (school_id, dept_id, email, entry_year, consent_privacy_at, password_hash) "
                       "VALUES ('mjc', 'mjc-kept2', 'b@mjc.ac.kr', 2026, now(), 'x')"))
    stats = load_all(engine)
    with engine.connect() as c:
        left = {r[0] for r in c.execute(text("SELECT code FROM dept_profiles WHERE code IN ('Z98','Z99')"))}
    assert left == {"Z98"}                                   # 가입한 학생이 있어 남은 학과가 가리키는 페이지는 남는다
    assert stats["stale_profiles_removed"] == 1
