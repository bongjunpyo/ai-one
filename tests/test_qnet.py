from pathlib import Path

import pytest

from pipeline.sources.qnet import QnetError, parse_qual_list, parse_schedule

FIX = Path(__file__).parent / "fixtures"


def test_qual_list_to_certifications():
    certs = parse_qual_list((FIX / "qnet_list.xml").read_text())
    c = certs[0]
    assert c["cert_id"] == "qnet-2290"
    assert (c["name"], c["source"], c["kind"]) == ("정보처리산업기사", "qnet_tech", "exam")
    assert (c["oblig_fld"], c["md_oblig_fld"]) == ("21", "211")


def test_grade_derived_from_name_not_series_label():
    # API는 산업기사·기사·서비스 1·2급을 모두 seriescd 03 "기사"로 준다 → 응시자격 규칙엔 등급이 필요
    grades = {c["name"]: c["grade"] for c in parse_qual_list((FIX / "qnet_list.xml").read_text())}
    assert grades == {"정보처리산업기사": "산업기사", "정보처리기사": "기사", "사회조사분석사2급": "서비스",
                      "미용사(일반)": "기능사", "예시전문자격": None}


def test_professional_qualification_source():
    certs = parse_qual_list((FIX / "qnet_list.xml").read_text())
    assert certs[1]["source"] == "qnet_prof"
    assert certs[1]["md_oblig_fld"] is None


def test_schedule_dates_become_iso_ranges():
    r = parse_schedule((FIX / "qnet_schedule.xml").read_text())[0]
    assert (r["impl_year"], r["impl_seq"], r["qualgb"]) == (2027, 1, "T")
    assert r["written_reg"] == ["2027-01-13", "2027-01-16"]
    assert r["written_exam"] == ["2027-02-15", "2027-03-04"]
    assert r["practical_pass"] == "2027-06-11"


def test_schedule_without_written_phase():
    r = parse_schedule((FIX / "qnet_schedule.xml").read_text())[1]
    assert r["written_reg"] is None and r["written_pass"] is None
    assert r["practical_exam"] == ["2027-07-01", "2027-07-10"]


def test_error_result_code_raises():
    with pytest.raises(QnetError, match="22"):
        parse_schedule((FIX / "qnet_error.xml").read_text())


from pipeline.sources.qnet import parse_trade_info


def _trade(j):
    return parse_trade_info((FIX / f"qnet_trade_{j}.xml").read_text(encoding="utf-8"))


def test_subjects_numbered_format():
    t = _trade("2290")
    assert t["name"] == "정보처리산업기사"
    assert t["subjects"] == {"written": ["정보시스템 기반 기술", "프로그래밍언어 활용", "데이터베이스 활용"],
                             "practical": ["정보처리 실무"]}
    assert t["related_depts"] == "모든학과 응시가능"


def test_subjects_comma_format():
    assert _trade("7798")["subjects"] == {"written": ["웹페이지구현", "웹페이지제작"], "practical": ["웹디자인 실무작업"]}


def test_old_names_found_in_official_text():
    assert _trade("7796")["old_names"] == ["컴퓨터그래픽스운용기능사"]
    assert _trade("7798")["old_names"] == ["웹디자인기능사"]
    assert _trade("2290")["old_names"] == []


def test_transient_error_code_is_retryable():
    import pytest
    with pytest.raises(QnetError) as e:
        parse_schedule('<response><header><resultCode>99</resultCode><resultMsg>x</resultMsg></header></response>')
    assert e.value.retryable


def test_fetch_uses_cached_raw_without_network(tmp_path, monkeypatch):
    from pipeline.sources import qnet
    ok = (FIX / "qnet_trade_2290.xml").read_text(encoding="utf-8")
    (tmp_path / "info_2290_20261015.xml").write_text(ok, encoding="utf-8")
    monkeypatch.setattr(qnet.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network")))
    assert qnet.fetch(qnet.INFO_URL, {"jmCd": "2290"}, tmp_path, "info_2290", use_cache=True) == ok


def test_cached_error_response_is_not_reused(tmp_path, monkeypatch):
    import io
    from pipeline.sources import qnet
    (tmp_path / "info_2290_20261015.xml").write_text((FIX / "qnet_error.xml").read_text(), encoding="utf-8")
    ok = (FIX / "qnet_trade_2290.xml").read_text(encoding="utf-8")
    monkeypatch.setenv("DATA_GO_KR_KEY", "k")
    monkeypatch.setattr(qnet.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(ok.encode()))
    assert qnet.fetch(qnet.INFO_URL, {"jmCd": "2290"}, tmp_path, "info_2290", use_cache=True) == ok


def test_subjects_with_alternate_end_marker():
    s = _trade("1050")["subjects"]
    assert s["written"][:2] == ["일반기계공학", "유압기기 및 건설기계안전관리"] and len(s["written"]) == 5
    assert s["practical"] == ["건설기계정비 작업"]


def test_non_name_header_not_taken_as_old_name():
    xml = ('<response><header><resultCode>00</resultCode></header><body><items><item>'
           '<contents>- 출제경향 본문</contents><infogb>출제경향</infogb><jmfldnm>수산양식기능사</jmfldnm>'
           '</item></items></body></response>')
    assert parse_trade_info(xml)["old_names"] == []


def test_empty_response_has_no_info():
    xml = '<response><header><resultCode>00</resultCode></header><body><items/></body></response>'
    t = parse_trade_info(xml)
    assert (t["name"], t["infos"], t["subjects"]) == (None, {}, {"written": [], "practical": []})
