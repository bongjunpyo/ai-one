"""수동 키워드 사전(data/dict/subject_keywords.json): 키가 실제 시험과목과 맞는지, 토목 계열 규칙이 의도대로 걸리는지."""
import json
from pathlib import Path

import pytest

from pipeline import subjects as exam
from pipeline.links import build_links
from pipeline.normalize import norm

ROOT = Path(__file__).resolve().parent.parent
KW = {k: v for k, v in json.loads((ROOT / "data/dict/subject_keywords.json").read_text(encoding="utf-8")).items()
      if not k.startswith("_")}
SUBJECTS, _ = exam.load(ROOT / "data/exam")


def _rules():
    return [(cid, key) for cid, rules in KW.items() for key in rules]


def test_every_rule_key_is_an_exam_subject():
    """links는 `phase:시험과목명` 정확 일치로 규칙을 찾는다 — 한 글자만 달라도 규칙이 조용히 무시된다."""
    bad = [(cid, key) for cid, key in _rules()
           if key.split(":", 1)[1] not in SUBJECTS.get(cid, {}).get(key.split(":", 1)[0], [])]
    assert bad == []


def test_rule_shape_and_no_keyword_in_both_lists():
    for cid, key in _rules():
        r = KW[cid][key]
        assert set(r) == {"core", "support", "exclude"} and all(isinstance(v, list) for v in r.values()), (cid, key)
        assert not {norm(w) for w in r["core"]} & {norm(w) for w in r["support"]}, (cid, key)   # 겹치면 support가 안 쓰임
        assert r["core"] or r["support"], (cid, key)


def _strength(cert, key, course):
    phase, name = key.split(":", 1)
    subj = {cert: [{"phase": phase, "ord": SUBJECTS[cert][phase].index(name) + 1, "name": name}]}
    links = build_links({"d": [{"course_id": "c", "name": course}]}, {"d": {cert}}, subj, KW)
    return links[0]["strength"] if links else None


# 토목·측량·지적 계열 (2026-10-19 사용자 위임으로 추가). core = 과목이 시험과목 그 자체, support = 일부가 겹침
CIVIL = [
    ("qnet-1250", "written:응용역학", "구조역학", "core"),
    ("qnet-1250", "written:응용역학", "마이다스구조해석실무(동계)", "support"),
    ("qnet-1250", "written:측량학", "측량학 및 실습", "core"),
    ("qnet-1250", "written:측량학", "드론사진측량학", "support"),                    # 사진측량은 측량학의 한 분야
    ("qnet-1250", "written:토질 및 기초", "지반공학", "core"),
    ("qnet-1250", "written:토질 및 기초", "연약지반 개량 및 지반설계 실무", "support"),
    ("qnet-1250", "practical:토목설계 및 시공 실무", "도로설계실무", "support"),
    ("qnet-1250", "practical:토목설계 및 시공 실무", "드론영상촬영활용", None),
    ("qnet-2240", "written:구조설계", "철근콘크리트공학Ⅰ", "core"),
    ("qnet-2240", "written:구조설계", "응용역학Ⅰ", "support"),
    ("qnet-2240", "written:측량 및 토질", "토질역학Ⅱ", "core"),
    ("qnet-2240", "written:수자원설계", "수리학Ⅰ", "core"),
    ("qnet-2600", "practical:토질 및 건설재료 시험", "토질시험", "core"),
    ("qnet-2600", "practical:토질 및 건설재료 시험", "토질역학Ⅰ", None),               # 이론 과목은 실기 준비가 아니다
    ("qnet-2600", "written:콘크리트공학", "철근콘크리트공학Ⅰ", "support"),             # 구조 과목이지 콘크리트 재료 과목이 아니다
    ("qnet-2600", "written:건설시공학", "토목시공학", "core"),
    ("qnet-1390", "written:지적측량", "지적삼각측량및실습", "core"),
    ("qnet-1390", "written:지적관계법규", "공간정보관리법", "core"),
    ("qnet-1390", "written:토지정보체계론", "토지정보시스템", "core"),
    ("qnet-1390", "practical:기초측량 및 세부측량", "지적확정측량", "core"),
    ("qnet-2340", "written:지적학", "AI지적학", "core"),
    ("qnet-1380", "written:지리정보시스템", "GIS 실습", "core"),
    ("qnet-1380", "written:지리정보시스템", "토지정보체계론", "support"),
    ("qnet-1380", "written:지리정보시스템", "토지공법연습", None),
    ("qnet-1380", "written:측량학", "측량학 및 실습", "core"),
    ("qnet-1380", "written:측량학", "수치사진측량학", "support"),
    ("qnet-1380", "written:사진측량 및 원격탐사", "사진측량 및 원격탐사", "core"),
    ("qnet-1380", "written:사진측량 및 원격탐사", "드론영상 3D해석", "support"),
    ("qnet-2330", "written:응용측량", "응용측량 및 실습(하계)", "core"),
    ("qnet-2330", "written:지리정보시스템(GIS) 및 위성측위시스템(GNSS)", "GPS", "core"),
    ("qnet-2048", "written:콘크리트 구조 및 유지관리", "철근콘크리트공학Ⅱ", "core"),
    ("qnet-2390", "written:건설재료 및 시공", "토목시공학(하계)", "core"),
    ("qnet-1750", "written:토질 및 기초", "지반공학", "core"),
]


@pytest.mark.parametrize("cert, key, course, expected", CIVIL)
def test_civil_family_rules(cert, key, course, expected):
    assert _strength(cert, key, course) == expected


def test_construction_safety_has_no_rule_without_a_matching_school_course():
    """건설안전의 안전·인간공학 과목에는 맞는 학교 과목이 없어 규칙을 두지 않았다 — 두 글자 일반어(안전)로 대신 걸지 않는다."""
    assert set(KW["qnet-1440"]) == {"written:건설재료", "written:건설시공"}
    assert set(KW["qnet-2390"]) == {"written:건설재료 및 시공"}
    assert _strength("qnet-1440", "written:산업재해 예방 및 안전보건교육", "승강기유지및안전관리") is None
