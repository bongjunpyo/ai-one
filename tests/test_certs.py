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
