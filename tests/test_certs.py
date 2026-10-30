import pytest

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


def test_whole_string_alias_before_trimming_tail():
    """사전 별칭이 원문 그대로면 그것으로 — `자격증` 꼬리를 떼고 찾다가 놓치지 않는다(JPT, 10-30)."""
    idx = build_index([{"cert_id": "l-jpt", "name": "JPT", "aliases": ["JPT 공인외국어 자격증"]}])
    assert resolve_many("JPT 공인외국어 자격증", idx) == ["l-jpt"]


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


IDX3 = build_index([
    {"cert_id": "q-b-hair", "name": "미용사(일반)"}, {"cert_id": "q-b-skin", "name": "미용사(피부)"},
    {"cert_id": "q-b-nail", "name": "미용사(네일)"}, {"cert_id": "q-b-make", "name": "미용사(메이크업)"},
    {"cert_id": "m-cos", "name": "맞춤형화장품조제관리사"},
    {"cert_id": "q-fm", "name": "소방설비기사(기계분야)"}, {"cert_id": "q-fe", "name": "소방설비기사(전기분야)"},
    {"cert_id": "q-re", "name": "신재생에너지발전설비기사(태양광)"},
    {"cert_id": "q-bio-a", "name": "생물분류기사(동물)"}, {"cert_id": "q-bio-p", "name": "생물분류기사(식물)"},
    {"cert_id": "q-tc", "name": "기술지도사(기술혁신관리)"}, {"cert_id": "q-ti", "name": "기술지도사(정보기술관리)"},
])


@pytest.mark.parametrize("raw, ids", [
    ("소방설비기사(전기)", ["q-fe"]),
    ("생물분류기사(동물분야)", ["q-bio-a"]),
    ("미용사(네일아트)", ["q-b-nail"]),
    ("신재생에너지발전설비기사(풍력)", []),     # 없는 분야 → 있는 분야로 바꾸지 않는다
    ("기술지도사(경영)", []),
])
def test_field_qualifier_must_match(raw, ids):
    assert resolve_many(raw, IDX3) == ids


def test_bare_name_still_expands_to_every_field():
    assert resolve_many("미용사", IDX3) == ["q-b-hair", "q-b-make", "q-b-nail", "q-b-skin"]


def test_missing_comma_between_two_names():
    # 학과 페이지(F05) 원문 그대로 — 쉼표가 빠져 두 자격이 한 항목
    assert resolve_many("미용사(피부)국가자격증 국가공인맞춤형화장품조제관리사", IDX3) == ["m-cos", "q-b-skin"]


def test_grade_after_noise_word_is_not_a_second_name():
    idx = build_index([{"cert_id": "w1", "name": "왁싱전문가 1급"}, {"cert_id": "w", "name": "왁싱전문가"}])
    assert resolve_many("왁싱전문가 자격증 1급", idx) == []


IDX4 = build_index([
    {"cert_id": "q-fm", "name": "소방설비기사(기계분야)"}, {"cert_id": "q-fe", "name": "소방설비기사(전기분야)"},
    {"cert_id": "q-fmi", "name": "소방설비산업기사(기계분야)"}, {"cert_id": "q-fei", "name": "소방설비산업기사(전기분야)"},
    {"cert_id": "q-b-hair", "name": "미용사(일반)"}, {"cert_id": "q-b-skin", "name": "미용사(피부)"},
    {"cert_id": "q-b-nail", "name": "미용사(네일)"}, {"cert_id": "q-b-make", "name": "미용사(메이크업)"},
    {"cert_id": "wp", "name": "워드프로세서"},
])


@pytest.mark.parametrize("raw, ids", [
    ("소방설비기사(기계, 전기)", ["q-fe", "q-fm"]),
    ("소방설비기사(기계·전기)", ["q-fe", "q-fm"]),
    ("소방설비기사(기계/전기)", ["q-fe", "q-fm"]),            # 괄호 안 `/`는 이름을 나누지 않는다
    ("소방설비(산업)기사(기계, 전기)", ["q-fe", "q-fei", "q-fm", "q-fmi"]),
    ("미용사(일반, 피부)", ["q-b-hair", "q-b-skin"]),
    ("소방설비기사(기계, 풍력)", []),                          # 하나라도 없는 분야면 판정 불가
])
def test_several_fields_in_parentheses(raw, ids):
    assert resolve_many(raw, IDX4) == ids


@pytest.mark.parametrize("raw, ids", [
    ("미용사(국가자격)", ["q-b-hair", "q-b-make", "q-b-nail", "q-b-skin"]),   # 분류 꼬리표는 분야가 아니다
    ("소방설비기사(국가기술자격)", ["q-fe", "q-fm"]),
])
def test_category_tag_is_not_a_field(raw, ids):
    assert resolve_many(raw, IDX4) == ids


@pytest.mark.parametrize("raw", ["워드프로세서 자격증 Ⅰ급", "워드프로세서 자격증 I급", "워드프로세서 자격증 초급"])
def test_other_grade_forms_after_noise_word_stay_one_name(raw):
    assert resolve_many(raw, IDX4) == []
