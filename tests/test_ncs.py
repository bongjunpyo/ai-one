from pipeline.sources.ncs import annotate_links, build_cert_units, ncs_evidence, talent_subclasses, unit_term

UNIT_ROWS = [
    {"능력단위코드": "2001020215_16v4", "자격종목명": "정보처리산업기사", "능력단위유형명": "필수", "능력단위명": "프로그래밍 언어 활용"},
    {"능력단위코드": "2001020101_14v2", "자격종목명": "정보처리산업기사", "능력단위유형명": "선택", "능력단위명": "네트워크 프로그래밍 구현"},
    {"능력단위코드": "1201010201_15v2", "자격종목명": "미용사(피부)", "능력단위유형명": "필수", "능력단위명": "피부미용 기기 활용"},
    {"능력단위코드": "9999999901_20v1", "자격종목명": "없는자격", "능력단위유형명": "필수", "능력단위명": "아무거나"},
]
CLASSES = {"20010202": "응용SW엔지니어링", "20010201": "SW아키텍처"}
NAMES = {"정보처리산업기사": "qnet-2290", "미용사(피부)": "qnet-7947"}
TALENT = {"응용소프트웨어개발자": ["20010202"], "공간디자이너": ["08020107"]}


def _units():
    units, _ = build_cert_units(UNIT_ROWS, CLASSES, lambda n: [NAMES[n]] if n in NAMES else [])
    return units


def test_build_cert_units_groups_by_cert_with_subclass():
    units, rep = build_cert_units(UNIT_ROWS, CLASSES, lambda n: [NAMES[n]] if n in NAMES else [])
    assert [u["name"] for u in units["qnet-2290"]] == ["네트워크 프로그래밍 구현", "프로그래밍 언어 활용"]
    assert units["qnet-2290"][1] == {"code": "2001020215_16v4", "name": "프로그래밍 언어 활용", "type": "필수",
                                     "subclass": "20010202", "subclass_name": "응용SW엔지니어링"}
    assert units["qnet-7947"][0]["subclass_name"] is None   # 분류표에 없는 세분류는 이름 없이 코드만
    assert rep["unresolved_certs"] == ["없는자격"]


def test_unit_term_drops_generic_words():
    assert unit_term("프로그래밍 언어 활용") == "프로그래밍언어"
    assert unit_term("네트워크 프로그래밍 구현") == "네트워크프로그래밍"


def test_unit_name_in_course_name():
    ev = ncs_evidence({"name": "프로그래밍언어", "talent_type": None}, _units()["qnet-2290"], TALENT)
    assert ev["units"] == ["프로그래밍 언어 활용"]


def test_shorter_course_name_does_not_match_longer_unit():
    ev = ncs_evidence({"name": "네트워크", "talent_type": None}, _units()["qnet-2290"], TALENT)
    assert ev["units"] == []


def test_unit_term_in_description():
    co = {"name": "앱개발", "description": "네트워크 프로그래밍 구현을 실습한다", "talent_type": None}
    assert ncs_evidence(co, _units()["qnet-2290"], TALENT)["units_description"] == ["네트워크 프로그래밍 구현"]


def test_talent_subclass_agrees_with_cert():
    ev = ncs_evidence({"name": "캡스톤디자인", "talent_type": "응용소프트웨어개발자"}, _units()["qnet-2290"], TALENT)
    assert (ev["talent_mapped"], ev["subclass"]) == (True, ["20010202"])


def test_talent_subclass_disagrees_with_cert():
    ev = ncs_evidence({"name": "캡스톤디자인", "talent_type": "공간디자이너"}, _units()["qnet-2290"], TALENT)
    assert (ev["talent_mapped"], ev["subclass"]) == (True, [])


def test_unmapped_talent():
    ev = ncs_evidence({"name": "캡스톤디자인", "talent_type": "모르는유형"}, _units()["qnet-2290"], TALENT)
    assert (ev["talent_mapped"], ev["subclass"]) == (False, [])


def test_talent_subclasses_splits_multiple_types():
    t = {"공간디자이너": ["08020107"], "제품디자이너": ["08020102"]}
    assert talent_subclasses("공간디자이너, 제품디자이너", t) == ["08020102", "08020107"]
    assert talent_subclasses("공간디자이너/ 제품디자이너", t) == ["08020102", "08020107"]
    assert talent_subclasses(None, t) == []


def test_annotate_only_certs_with_ncs_units():
    links = [{"course_id": "c1", "cert_id": "qnet-2290"}, {"course_id": "c1", "cert_id": "qnet-1111"}]
    courses = {"c1": {"name": "프로그래밍언어", "talent_type": "응용소프트웨어개발자"}}
    out = annotate_links(links, courses, _units(), TALENT)
    assert out[0]["ncs"]["units"] == ["프로그래밍 언어 활용"] and out[0]["ncs"]["subclass"] == ["20010202"]
    assert "ncs" not in out[1]                              # 과정평가형 대상이 아닌 자격은 NCS 근거 없음
