from pipeline.certs import build_index, resolve

DICT = [
    {"cert_id": "lang-toeic", "name": "TOEIC", "aliases": ["토익"]},
    {"cert_id": "lang-jlpt", "name": "JLPT", "aliases": ["일본어능력시험"]},
    {"cert_id": "qnet-1321", "name": "정보처리산업기사", "aliases": []},
]


def test_exact_name_with_spacing():
    assert resolve("정보처리 산업기사", build_index(DICT)) == "qnet-1321"


def test_bullet_prefix():
    assert resolve("• TOEIC", build_index(DICT)) == "lang-toeic"


def test_paren_alias_resolves():
    assert resolve("토익(TOEIC)", build_index(DICT)) == "lang-toeic"


def test_unclosed_paren_alias_resolves():
    assert resolve("일본어능력시험(JLPT", build_index(DICT)) == "lang-jlpt"


def test_unknown_returns_none():
    assert resolve("ISO 9000/14000 품질경영진단사/심사원", build_index(DICT)) is None


def test_alias_collision_is_rejected():
    import pytest
    bad = DICT + [{"cert_id": "x", "name": "토익", "aliases": []}]
    with pytest.raises(ValueError):
        build_index(bad)


def test_alias_only_entry_extends_existing_cert():
    idx = build_index(DICT + [{"cert_id": "qnet-1321", "aliases": ["정보처리 산업기사(구)"]}])
    assert resolve("정보처리 산업기사(구)", idx) == "qnet-1321"


from pipeline.certs import resolve_many

IDX2 = build_index([
    {"cert_id": "q-e", "name": "전기기사"}, {"cert_id": "q-ei", "name": "전기산업기사"},
    {"cert_id": "q-ci", "name": "컬러리스트산업기사"}, {"cert_id": "q-c", "name": "컬러리스트기사"},
    {"cert_id": "q-y3", "name": "3급 청소년지도사"},
    {"cert_id": "q-fm", "name": "소방설비기사(기계분야)"}, {"cert_id": "q-fe", "name": "소방설비기사(전기분야)"},
    {"cert_id": "k-com", "name": "컴퓨터활용능력"},
])


def test_paren_grade_expands_to_both():
    assert resolve_many("전기(산업)기사", IDX2) == ["q-e", "q-ei"]


def test_slash_with_grade_only_part():
    assert resolve_many("컬러리스트산업기사/기사", IDX2) == ["q-c", "q-ci"]


def test_trailing_grade_moves_front():
    assert resolve_many("청소년지도사 3급(면접시험, 2027년 이후 2급 취득)", IDX2) == ["q-y3"]


def test_field_variants_by_prefix():
    assert resolve_many("소방설비(산업)기사", IDX2) == ["q-fe", "q-fm"]


def test_trailing_noise_words():
    assert resolve_many("컴퓨터 활용능력 자격증", IDX2) == ["k-com"]


def test_unknown_stays_empty():
    assert resolve_many("관관통역안내원", IDX2) == []
