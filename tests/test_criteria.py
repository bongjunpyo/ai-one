from pathlib import Path

from pipeline.sources.criteria import parse_criteria

PDF = Path(__file__).parent / "fixtures" / "qnet_criteria_2290.pdf"


def test_meta():
    c = parse_criteria(PDF)
    assert (c["name"], c["period"]) == ("정보처리산업기사", ["2025-01-01", "2027-12-31"])


def test_written_subjects_in_order():
    assert [s["name"] for s in parse_criteria(PDF)["written"]] == \
        ["정보시스템 기반 기술", "프로그래밍언어 활용", "데이터베이스 활용"]


def test_rowspan_carried_and_numbers_stripped():
    first = parse_criteria(PDF)["written"][0]["items"][:3]
    assert first[0] == {"major": "응용 SW 기초 기술활용", "detail": "운영체제 기초 활용", "subdetail": "운영체제 개념"}
    assert first[2]["detail"] == "운영체제 기초 활용" and first[2]["subdetail"] == "운영체제 기본명령어"


def test_network_items_present():
    subs = [i["subdetail"] for i in parse_criteria(PDF)["written"][0]["items"]]
    assert "OSI-7 계층" in subs and "TCP/UDP" in subs


def test_practical_sentence_split_across_pages_rejoined():
    items = parse_criteria(PDF)["practical"][0]["items"]
    assert not any(i["subdetail"].startswith(("이스의", "을 정의", "을 조회")) for i in items)
    assert all(i["subdetail"].endswith(("다.", "다")) for i in items)   # 원문 1건은 마침표 없음


from pipeline.sources.criteria import criteria_terms, split_group


def test_terms_from_items_drop_generic_words():
    items = [{"major": "응용 SW 기초 기술활용", "detail": "운영체제 기초 활용", "subdetail": "운영체제 종류 및 특징"},
             {"major": "응용 SW 기초 기술활용", "detail": "네트워크 기초 활용", "subdetail": "OSI-7 계층"}]
    assert criteria_terms(items) == ["osi7계층", "네트워크", "운영체제"]


def test_practical_uses_detail_only():
    items = [{"major": "SQL활용", "detail": "기본 SQL 작성하기", "subdetail": "테이블의 데이터를 조회하는 명령문을 작성할 수 있다."}]
    assert criteria_terms(items, practical=True) == ["sql"]


def test_split_combined_subject_names():
    assert split_group("프로그래밍 언어|응용SW기초기술|SQL 활용") == ["프로그래밍 언어", "응용SW기초기술", "SQL 활용"]
    assert split_group("시각디자인일반,컴퓨터그래픽") == ["시각디자인일반", "컴퓨터그래픽"]
    assert split_group("데이터베이스 활용") == ["데이터베이스 활용"]


from pipeline.sources.criteria import attach_terms, current_version


def test_current_version_by_date():
    vs = [{"period": ["2025-01-01", "2026-12-31"]}, {"period": ["2027-01-01", "2029-12-31"]}]
    assert current_version(vs, "2026-10-16") is vs[0]
    assert current_version(vs, "2027-03-01") is vs[1]
    assert current_version([vs[1]], "2026-10-16") is vs[1]          # 아직 시작 전이면 가장 이른 미래 버전


def test_attach_terms_including_combined_group():
    subjects = [{"phase": "written", "ord": 1, "name": "프로그래밍 언어"}, {"phase": "written", "ord": 2, "name": "SQL 활용"},
                {"phase": "practical", "ord": 1, "name": "기초프로그래밍 실무"}]
    version = {"written": [{"name": "프로그래밍 언어|SQL 활용", "items": [
                   {"major": "SQL 작성 및 활용", "detail": "기본 SQL 작성", "subdetail": "조인"}]}],
               "practical": [{"name": "기초프로그래밍 실무", "items": [{"major": "x", "detail": "디버깅하기", "subdetail": "문장"}]}]}
    out = attach_terms(subjects, version)
    assert out[0]["terms"] == out[1]["terms"] == ["sql", "조인"] and out[0]["combined"] is True
    assert out[2]["terms"] == ["디버깅"] and out[2]["combined"] is False


def test_attach_terms_tolerates_one_character_typo():
    """Q-Net 취득방법 `컴퓨터그래픽윤용 실무`(오타) ↔ 출제기준 `컴퓨터그래픽운용 실무`: 같은 길이에 한 글자만 다르면 같은 과목."""
    subjects = [{"phase": "practical", "ord": 1, "name": "컴퓨터그래픽윤용 실무"}]
    version = {"written": [], "practical": [{"name": "컴퓨터그래픽운용 실무", "items": [
        {"major": "x", "detail": "레이아웃 디자인", "subdetail": ""}]}]}
    assert attach_terms(subjects, version)[0]["terms"] == ["레이아웃디자인"]


def test_unmatched_groups_reported():
    from pipeline.sources.criteria import unmatched_groups
    subjects = [{"phase": "practical", "ord": 1, "name": "산업안전 실무"}]
    version = {"written": [], "practical": [{"name": "산업안전관리실무", "items": []}]}
    assert unmatched_groups(subjects, version) == [("practical", "산업안전관리실무")]


def test_short_names_need_exact_match():
    """짧은 이름은 한 글자 차이도 다른 과목이다 (`전기기기` ≠ `전자기기`)."""
    subjects = [{"phase": "written", "ord": 1, "name": "전자기기"}]
    version = {"written": [{"name": "전기기기", "items": [{"major": "x", "detail": "변압기", "subdetail": ""}]}], "practical": []}
    assert attach_terms(subjects, version)[0]["terms"] == []
