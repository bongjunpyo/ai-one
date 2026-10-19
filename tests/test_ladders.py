from pathlib import Path

from pipeline.ladders import build_ladders, certs_from_entries, ladder_members
from pipeline.run import load_cert_dict

DICT = Path(__file__).resolve().parent.parent / "data" / "dict"


def _c(cid, name, grade, aliases=()):
    return {"cert_id": cid, "name": name, "grade": grade, "aliases": list(aliases)}


def test_same_occupation_across_grades():
    certs = [_c("e", "전기기사", "기사"), _c("ei", "전기산업기사", "산업기사"), _c("ef", "전기기능사", "기능사"),
             _c("x", "건축기사", "기사")]
    assert build_ladders(certs) == {"e": "전기", "ei": "전기", "ef": "전기"}      # 한 단계뿐인 건축은 사다리가 아니다


def test_field_qualifier_stays_in_the_key():
    certs = [_c("a", "소방설비기사(기계분야)", "기사"), _c("b", "소방설비산업기사(기계분야)", "산업기사"),
             _c("c", "소방설비기사(전기분야)", "기사"), _c("d", "소방설비산업기사(전기분야)", "산업기사")]
    got = build_ladders(certs)
    assert got["a"] == got["b"] == "소방설비(기계분야)" and got["c"] == got["d"] == "소방설비(전기분야)"


def test_renamed_foundation_cert_joins_through_old_name():
    # 프로그래밍기능사는 Q-Net 본문에서 옛 이름이 「정보처리기능사」 — 정보처리 사다리의 기능사 단계
    certs = [_c("g", "정보처리기사", "기사"), _c("gi", "정보처리산업기사", "산업기사"),
             _c("p", "프로그래밍기능사", "기능사", ["정보처리기능사"])]
    got = build_ladders(certs)
    assert got["p"] == "정보처리"
    assert ladder_members(got, certs, "g") == [("기능사", "p"), ("산업기사", "gi"), ("기사", "g")]


def test_old_name_does_not_override_a_real_ladder():
    # 이미 자기 이름으로 사다리가 있으면 옛 이름으로 옮기지 않는다
    certs = [_c("w", "웹디자인개발기능사", "기능사", ["웹디자인기능사"]), _c("wi", "웹디자인개발산업기사", "산업기사"),
             _c("o", "웹디자인산업기사", "산업기사"), _c("ow", "웹디자인기사", "기사")]
    got = build_ladders(certs)
    assert got["w"] == "웹디자인개발"


def test_grade_must_match_the_name():
    assert build_ladders([_c("a", "전기기사", "산업기사"), _c("b", "전기산업기사", "산업기사")]) == {}


def test_two_certs_for_one_grade_is_ambiguous_and_skipped():
    certs = [_c("a", "전기기사", "기사"), _c("a2", "전기기사", "기사"), _c("b", "전기산업기사", "산업기사")]
    assert build_ladders(certs) == {}


def test_real_dictionary():
    got = build_ladders(certs_from_entries(load_cert_dict(DICT)))
    assert len(set(got.values())) >= 90
    jungbo = [cid for cid, k in got.items() if k == "정보처리"]
    assert sorted(jungbo) == ["qnet-1320", "qnet-2290", "qnet-6921"]          # 기사 · 산업기사 · 기능사(프로그래밍)
    assert {got[c] for c in ("qnet-7780", "qnet-2140", "qnet-1150")} == {"전기"}
