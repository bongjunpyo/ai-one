from pipeline.links import build_links, subject_tokens

SUBJECTS = {"qnet-2290": [
    {"phase": "written", "ord": 1, "name": "정보시스템 기반 기술"},
    {"phase": "written", "ord": 3, "name": "데이터베이스 활용"},
]}
COURSES = {"mjc-itc": [
    {"course_id": "mjc-itc-운영체제", "name": "운영체제"},
    {"course_id": "mjc-itc-데이터베이스", "name": "데이터베이스"},
    {"course_id": "mjc-itc-캡스톤디자인", "name": "캡스톤디자인"},
], "mjc-ceo": [{"course_id": "mjc-ceo-데이터베이스마케팅", "name": "데이터베이스마케팅"}]}
DEPT_CERTS = {"mjc-itc": {"qnet-2290"}}            # 경영학과는 정보처리산업기사를 안내하지 않음
MANUAL = {"qnet-2290": {"written:정보시스템 기반 기술": {"core": ["운영체제"], "support": [], "exclude": []}}}


def _by_course(links):
    return {(l["course_id"], l["subject"]): l for l in links}


def test_generic_words_dropped_from_subject():
    assert subject_tokens("데이터베이스 활용") == ["데이터베이스"]
    assert subject_tokens("정보시스템 기반 기술") == ["정보시스템"]


def test_auto_token_match_is_support_estimated():
    l = _by_course(build_links(COURSES, DEPT_CERTS, SUBJECTS, {}))[("mjc-itc-데이터베이스", "written:3")]
    assert (l["strength"], l["basis"], l["confidence"], l["matched"]) == ("support", "keyword_auto", "estimated",
                                                                          ["데이터베이스"])


def test_manual_core_keyword():
    l = _by_course(build_links(COURSES, DEPT_CERTS, SUBJECTS, MANUAL))[("mjc-itc-운영체제", "written:1")]
    assert (l["strength"], l["basis"]) == ("core", "keyword_manual")


def test_only_depts_listing_the_cert():
    assert not any(l["course_id"].startswith("mjc-ceo") for l in build_links(COURSES, DEPT_CERTS, SUBJECTS, {}))


def test_exclude_word_blocks_match():
    manual = {"qnet-2290": {"written:데이터베이스 활용": {"core": ["데이터베이스"], "support": [], "exclude": ["데이터베이스"]}}}
    assert ("mjc-itc-데이터베이스", "written:3") not in _by_course(build_links(COURSES, DEPT_CERTS, SUBJECTS, manual))


def test_unrelated_course_not_linked():
    assert not any(l["course_id"] == "mjc-itc-캡스톤디자인" for l in build_links(COURSES, DEPT_CERTS, SUBJECTS, MANUAL))


def test_manual_entry_replaces_auto_for_that_subject():
    manual = {"qnet-2290": {"written:데이터베이스 활용": {"core": ["SQL"], "support": [], "exclude": []}}}
    assert ("mjc-itc-데이터베이스", "written:3") not in _by_course(build_links(COURSES, DEPT_CERTS, SUBJECTS, manual))


def test_overbroad_auto_subject_dropped_but_reported():
    from pipeline.links import MAX_COURSES, drop_overbroad
    many = [{"course_id": f"c{i}", "cert_id": "x", "subject": "written:1", "dept_id": "d",
             "basis": "keyword_auto", "strength": "support"} for i in range(MAX_COURSES + 1)]
    manual = [dict(many[0], basis="keyword_manual", course_id="m")]
    kept, dropped = drop_overbroad(many + manual)
    assert kept == manual                                   # 수동 사전 연결은 남김
    assert dropped == [{"dept_id": "d", "cert_id": "x", "subject": "written:1", "courses": MAX_COURSES + 1}]


def test_description_match_is_support_with_own_basis():
    courses = {"mjc-itc": [{"course_id": "mjc-itc-시스템보안", "name": "시스템보안",
                            "description": "운영체제의 접근 통제와 계정 관리를 실습한다."}]}
    l = _by_course(build_links(courses, DEPT_CERTS, SUBJECTS, MANUAL))[("mjc-itc-시스템보안", "written:1")]
    assert (l["strength"], l["basis"], l["matched"]) == ("support", "keyword_manual_description", ["운영체제"])


def test_name_match_wins_over_description():
    courses = {"mjc-itc": [{"course_id": "mjc-itc-운영체제", "name": "운영체제", "description": "운영체제 원리"}]}
    l = _by_course(build_links(courses, DEPT_CERTS, SUBJECTS, MANUAL))[("mjc-itc-운영체제", "written:1")]
    assert (l["strength"], l["basis"]) == ("core", "keyword_manual")


def test_auto_description_ignores_short_tokens():
    subjects = {"qnet-2290": [{"phase": "written", "ord": 9, "name": "측량 실무"}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-x", "name": "공간정보", "description": "측량 기초를 다룬다"}]}
    assert build_links(courses, DEPT_CERTS, subjects, {}) == []


def test_strategy_is_generic():
    assert subject_tokens("색채디자인 전략") == ["색채디자인"]


def test_trailing_particle_removed():
    assert subject_tokens("피부의 이해") == ["피부", "이해"]


def test_short_generic_words_are_not_auto_tokens():
    """두 글자 일반어 9개(설비·기구·장치·전기·기계·안전·시험·재료·정비)는 자동 핵심어에서 뺀다 — 사용자 확정 2026-10-19."""
    assert subject_tokens("기계·기구 및 설비 안전 관리") == []
    assert subject_tokens("전기 장치 시험") == []
    assert subject_tokens("재료 정비") == []
    assert subject_tokens("측량 및 토질") == ["측량", "토질"]          # 다른 두 글자 낱말은 그대로
    assert subject_tokens("전기회로") == ["전기회로"]                  # 세 글자 이상은 그대로


def test_short_generic_word_does_not_link_across_word_boundary():
    """`승강기구조`의 `기구`처럼 낱말 경계를 넘어 걸리는 연결은 만들지 않는다."""
    subj = {"qnet-2290": [{"phase": "written", "ord": 2, "name": "3D프린터 회로 및 기구"}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-승강기구조", "name": "승강기구조"}]}
    assert build_links(courses, DEPT_CERTS, subj, {}) == []


def test_other_two_char_token_still_links():
    subj = {"qnet-2290": [{"phase": "written", "ord": 4, "name": "측량 및 토질"}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-3차원측량및실습", "name": "3차원측량및실습"}]}
    l = build_links(courses, DEPT_CERTS, subj, {})[0]
    assert (l["basis"], l["matched"]) == ("keyword_auto", ["측량"])


def test_blocked_short_word_is_still_usable_as_manual_keyword():
    """막는 건 자동 핵심어뿐 — 사람이 사전에 적은 키워드는 그대로 쓴다."""
    manual = {"qnet-2290": {"written:3D프린터 회로 및 기구": {"core": ["기구"], "support": [], "exclude": []}}}
    subj = {"qnet-2290": [{"phase": "written", "ord": 2, "name": "3D프린터 회로 및 기구"}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-기구설계", "name": "기구설계"}]}
    l = build_links(courses, DEPT_CERTS, subj, manual)[0]
    assert (l["strength"], l["basis"]) == ("core", "keyword_manual")


SUBJ_T = {"qnet-2290": [{"phase": "written", "ord": 1, "name": "정보시스템 기반 기술", "terms": ["형상관리", "프로토콜"]}]}


def test_criteria_term_in_course_name():
    courses = {"mjc-itc": [{"course_id": "mjc-itc-통신프로토콜", "name": "통신프로토콜"}]}
    l = build_links(courses, DEPT_CERTS, SUBJ_T, {})[0]
    assert (l["strength"], l["basis"], l["matched"]) == ("support", "criteria_term", ["프로토콜"])


def test_criteria_term_in_description():
    courses = {"mjc-itc": [{"course_id": "mjc-itc-x", "name": "소프트웨어실무", "description": "Git 기반 형상관리를 실습한다"}]}
    l = build_links(courses, DEPT_CERTS, SUBJ_T, {})[0]
    assert (l["basis"], l["matched"]) == ("criteria_term_description", ["형상관리"])


def test_keyword_link_gets_criteria_corroboration():
    subj = {"qnet-2290": [{"phase": "written", "ord": 1, "name": "정보시스템 기반 기술", "terms": ["운영체제"]}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-운영체제", "name": "운영체제"}]}
    l = build_links(courses, DEPT_CERTS, subj, MANUAL)[0]
    assert (l["basis"], l["criteria_matched"]) == ("keyword_manual", ["운영체제"])


def test_combined_group_terms_only_corroborate():
    subj = {"qnet-2290": [{"phase": "written", "ord": 2, "name": "SQL 활용", "terms": ["네트워크"], "combined": True}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-네트워크1", "name": "네트워크I"}]}
    assert build_links(courses, DEPT_CERTS, subj, {}) == []          # 통합 필기 용어로는 새 연결을 만들지 않음


def test_short_criteria_term_neither_links_nor_corroborates():
    """두 글자 용어는 다른 단어 속에서 우연히 걸린다: `로그` ⊂ `프로그래밍`."""
    subj = {"qnet-2290": [{"phase": "written", "ord": 1, "name": "정보시스템 기반 기술", "terms": ["로그", "운영체제"]}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-p", "name": "프로그래밍언어심화"},
                           {"course_id": "mjc-itc-운영체제", "name": "운영체제"}]}
    links = _by_course(build_links(courses, DEPT_CERTS, subj, MANUAL))
    assert ("mjc-itc-p", "written:1") not in links
    assert links[("mjc-itc-운영체제", "written:1")]["criteria_matched"] == ["운영체제"]


def test_broad_criteria_term_only_corroborates():
    """`인터넷` 같은 넓은 말 하나로는 새 연결을 만들지 않지만, 키워드 연결의 교차 확인 근거는 된다."""
    subj = {"qnet-2290": [{"phase": "written", "ord": 1, "name": "정보시스템 기반 기술", "terms": ["인터넷", "네트워크"]}]}
    courses = {"mjc-itc": [{"course_id": "mjc-itc-i", "name": "인터넷콘텐츠"},
                           {"course_id": "mjc-itc-n", "name": "네트워크I"}]}
    manual = {"qnet-2290": {"written:정보시스템 기반 기술": {"core": ["네트워크"], "support": [], "exclude": []}}}
    links = _by_course(build_links(courses, DEPT_CERTS, subj, manual))
    assert ("mjc-itc-i", "written:1") not in links
    assert links[("mjc-itc-n", "written:1")]["criteria_matched"] == ["네트워크"]
