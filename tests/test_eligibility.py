import json
from pathlib import Path

from pipeline.sources.eligibility import parse_grade, read_capture

FIX = Path(__file__).parent / "fixtures"


def _grade(g):
    return parse_grade(read_capture(FIX / f"qnet_eligibility_{g}.json")["text"])


def test_industrial_engineer_paths_verbatim():
    d = _grade(31)
    assert d["grade"] == "산업기사" and d["intro"] == "다음 각 호의 어느 하나에 해당하는 사람"
    assert [p["label"] for p in d["paths"]] == [
        "기능사 등급 이상의 자격을 취득한 후 응시하려는 종목이 속하는 동일 및 유사 직무분야에 1년 이상 실무에 종사한 사람",
        "응시하려는 종목이 속하는 동일 및 유사 직무분야의 다른 종목의 산업기사 등급 이상의 자격을 취득한 사람",
        "관련학과의 2년제 또는 3년제 전문대학졸업자 등 또는 그 졸업예정자",
        "관련학과의 대학졸업자 등 또는 그 졸업예정자",
        "동일 및 유사 직무분야의 산업기사 수준 기술훈련과정 이수자 또는 그 이수예정자",
        "응시하려는 종목이 속하는 동일 및 유사 직무분야에서 2년 이상 실무에 종사한 사람",
        "고용노동부령으로 정하는 기능경기대회 입상자",
        "외국에서 동일한 종목에 해당하는 자격을 취득한 사람",
    ]


def test_engineer_college_graduate_needs_four_year_degree():
    # 기사: 전문대는 졸업 후 실무 경력이 붙는다 — 졸업(예정)자만으로 되는 것은 4년제(대학) 졸업자
    paths = [p["label"] for p in _grade(30)["paths"]]
    assert "관련학과의 대학졸업자등 또는 그 졸업예정자" in paths
    assert any(p.startswith("2년제 전문대학 관련학과 졸업자등으로서") and "2년 이상 실무" in p for p in paths)
    assert not any(p.startswith("관련학과의 2년제") for p in paths)


def test_path_wrapped_inside_parentheses_is_one_path():
    # 기술사 원문: 괄호 안에서 줄이 바뀐다
    paths = [p["label"] for p in _grade(10)["paths"]]
    assert len(paths) == 11
    assert paths[0].startswith("기사 자격을 취득한 후") and "유사 직무분야를 포함한다. 이하 “동일 및 유사 직무분야”라 한다)에서 4년" in paths[0]
    assert paths[0].endswith("4년 이상 실무에 종사한 사람")


def test_definitions_split_per_term():
    d = _grade(31)["definitions"]
    assert all(set(x) == {"term", "text"} for x in d)
    assert [x["term"] for x in d] == ["졸업자등", "졸업예정자", None, "이수자", "이수예정자"]     # 따옴표 용어가 없는 문장은 null
    assert all(x["text"].startswith("“" + x["term"] + "”") for x in d if x["term"])        # 문장은 원문 그대로 둔다(용어를 떼지 않음)
    assert next(x for x in d if x["term"] is None)["text"].startswith("「고등교육법」 제50조의2")   # 전공심화 학사 = 대학졸업자
    grad = next(x["text"] for x in d if x["term"] == "졸업예정자")
    assert "필기시험일" in grad and "최종 학년에 재학 중인 사람" in grad
    assert len(d) == 5


def test_definition_term_only_from_leading_quote():
    from pipeline.sources.eligibility import split_definition
    assert split_definition("“졸업예정자”란 국가기술자격 검정의 …") == {"term": "졸업예정자", "text": "“졸업예정자”란 국가기술자격 검정의 …"}
    assert split_definition("“이수자”이란 …")["term"] == "이수자"                 # 이란/란 둘 다
    assert split_definition("「고등교육법」 제50조의2에 따른 …")["term"] is None
    # 문장 가운데의 따옴표 용어(예: “대학등”이라 한다)는 정의 대상이 아니다
    assert split_definition("대학(수업연한이 4년 이상인 학교, 이하 “대학등”이라 한다)을 말한다.")["term"] is None


def test_no_restriction_grade():
    d = _grade(40)
    assert d["grade"] == "기능사" and d["paths"] == [] and d["unrestricted"] is True


def test_step_writes_all_grades_with_hashes_and_keeps_checked_at(tmp_path):
    import shutil

    from pipeline.run import main
    raw = tmp_path / "raw"; raw.mkdir()
    for g in (10, 30, 31, 40):
        shutil.copy(FIX / f"qnet_eligibility_{g}.json", raw / f"elig_{g}.json")
    out = tmp_path / "exam"
    main(["qnet-eligibility", "--raw", str(raw), "--out", str(out)])
    d = json.loads((out / "qnet_eligibility.json").read_text(encoding="utf-8"))
    assert list(d["grades"]) == ["기술사", "기사", "산업기사", "기능사"]
    assert d["grades"]["산업기사"]["source"]["url"].endswith("gradeType=31&gSite=Q&gId=")
    assert len(d["grades"]["산업기사"]["source"]["sha256"]) == 64
    d["checked_at"] = "2026-01-01"
    (out / "qnet_eligibility.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    main(["qnet-eligibility", "--raw", str(raw), "--out", str(out)])           # 원문이 같으면 확인일 유지
    assert json.loads((out / "qnet_eligibility.json").read_text(encoding="utf-8"))["checked_at"] == "2026-01-01"


def test_step_rejects_empty_capture(tmp_path):
    import pytest

    from pipeline.run import main
    raw = tmp_path / "raw"; raw.mkdir()
    (raw / "elig_10.json").write_text(json.dumps({"grade": "기술사", "url": "u", "text": ""}), encoding="utf-8")
    with pytest.raises(SystemExit, match="기술사"):
        main(["qnet-eligibility", "--raw", str(raw), "--out", str(tmp_path / "exam")])


def _kinds(g):
    return [(p["kind"], p["judgeable"]) for p in _grade(g)["paths"]]


def test_industrial_engineer_path_kinds():
    # 서비스 데이터(학과·학년·내 자격)로 판정할 수 있는 것은 학력·기존 자격뿐 — 실무경력·훈련·대회·외국 자격은 판정하지 않는다
    assert _kinds(31) == [("experience", False), ("cert", True), ("education", True), ("education", True),
                          ("training", False), ("experience", False), ("competition", False), ("foreign", False)]


def test_engineer_path_kinds():
    k = _kinds(30)
    assert k[0] == ("experience", False) and k[2] == ("cert", True) and k[3] == ("education", True)
    assert k[4] == ("experience", False) and k[5] == ("experience", False)     # 전문대 졸업 + 실무 = 경력이 붙는 경로
    assert k[6] == ("training", False) and k[-1] == ("foreign", False)


def test_summaries_for_the_three_grades():
    from pipeline.sources.eligibility import SUMMARY
    assert set(SUMMARY) == {"기능사", "산업기사", "기사"}
    assert "제한이 없" in SUMMARY["기능사"]
    assert "전문대" in SUMMARY["기사"] and "산업기사" in SUMMARY["기사"]       # 전문대 졸업(예정)자만으로는 기사 불가를 말한다


def test_step_output_has_structured_paths_and_summary(tmp_path):
    import shutil

    from pipeline.run import main
    raw = tmp_path / "raw"; raw.mkdir()
    for g in (30, 31, 40):
        shutil.copy(FIX / f"qnet_eligibility_{g}.json", raw / f"elig_{g}.json")
    main(["qnet-eligibility", "--raw", str(raw), "--out", str(tmp_path)])
    d = json.loads((tmp_path / "qnet_eligibility.json").read_text(encoding="utf-8"))["grades"]
    assert d["기사"]["paths"][0] == {"label": d["기사"]["paths"][0]["label"], "kind": "experience", "judgeable": False}
    assert d["기사"]["summary"] and d["산업기사"]["summary"] and d["기능사"]["summary"]
    assert d["기능사"]["paths"] == [] and d["기능사"]["unrestricted"] is True
