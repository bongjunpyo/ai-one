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


def _how(text):
    from xml.sax.saxutils import escape
    xml = ('<response><header><resultCode>00</resultCode></header><body><items><item>'
           f'<contents>{escape(text)}</contents><infogb>취득방법</infogb><jmfldnm>X</jmfldnm>'
           '</item></items></body></response>')
    return parse_trade_info(xml)["subjects"]


# 취득방법 원문(data/raw/qnet/info) 그대로 — 종목마다 표기가 달라 생긴 가짜 과목·잘린 과목
@pytest.mark.parametrize("how, written, practical", [
    # 괄호 안 쉼표는 과목 구분이 아니다 (미용사(일반))
    ("시험과목 - 필기 : 헤어스타일연출 및 두피모발관리(공중위생관리학, 피부의 이해, 화장품 분류 포함)등에 관한 사항 "
     "- 실기 :미용실무 검정방법 - 필기 : 객관식 4지 택일형, 60문항(60분)",
     ["헤어스타일연출 및 두피모발관리(공중위생관리학, 피부의 이해, 화장품 분류 포함)등에 관한 사항"], ["미용실무"]),
    # ',등에 관한 사항'은 앞 과목의 꼬리 (미용사(메이크업))
    ("시험과목 - 필기 : 이미지 연풀 및 메이크업 디자인(공중위생관리학, 피부의 이해, 화장품 분류 포함),등에 관한 사항 "
     "- 실기 :메이크업 실무 검정방법",
     ["이미지 연풀 및 메이크업 디자인(공중위생관리학, 피부의 이해, 화장품 분류 포함)등에 관한 사항"], ["메이크업 실무"]),
    # 필기시험 없음 — 적힌 과목은 실기 (석공기능사)
    ("시험과목 : 석재붙임(건식, 습식)(필기시험 없음) 검정방법 : 작업형(3시간 30분정도, 100점)",
     [], ["석재붙임(건식, 습식)"]),
    # '해당 없음'은 과목이 아니다 (봉제기능사)
    ("시험과목 - 필기 : 해당 없음(실기시험만 시행) - 실기 : 봉제 실무 검정방법 - 실기 : 작업형 (5시간 정도)",
     [], ["봉제 실무"]),
    # 원문 오타 '검벙방법'도 끝 표시 (측량기능사)
    ("시험과목 - 필기 : 측량학, 응용측량 - 실기 : 측량작업 검벙방법 - 필기 : 객관식 4지 택일형 60문항(60분) "
     "- 실기 : 작업형(1시간 30분 정도, 100점) 합격기준 - 필기 : 100점",
     ["측량학", "응용측량"], ["측량작업"]),
    # '필기(4과목) :' · 번호 앞 공백 없음 (섬유기사)
    ("시험과목 - 필기(4과목) : 1.섬유소재2.섬유생산 3.염색가공 4.섬유시험 - 실기 : 섬유생산 및 염색가공 실무 검정방법",
     ["섬유소재", "섬유생산", "염색가공", "섬유시험"], ["섬유생산 및 염색가공 실무"]),
    # 콜론 없는 '- 필기 1.' · '실기시험 :' (화훼장식기사)
    ("시험과목 - 필기 1. 화훼재료 및 형태학 2. 화훼품질유지 및 관리론 3. 화훼장식학 - 실기시험 : 화훼장식 디자인 실무 검정방법",
     ["화훼재료 및 형태학", "화훼품질유지 및 관리론", "화훼장식학"], ["화훼장식 디자인 실무"]),
    # 번호 앞 쉼표가 과목명에 남지 않는다 (화공기사)
    ("시험과목 - 필기 1.공업합성, 2. 단위공정관리, 3. 반응운전, 4. 화공계측제어 - 실기 : 화학장치운전 및 화학제품제 실무 검정방법",
     ["공업합성", "단위공정관리", "반응운전", "화공계측제어"], ["화학장치운전 및 화학제품제 실무"]),
    # '필기 및 면접' · 응시자격에서 끝 (기상예보기술사)
    ("시험과목 - 필기 및 면접 : 실황예보, 단기예보, 중?장기예보, 산업기상예보 및 그 응용에 관한 사항 응시자격 "
     "- 기사취득후 실무경력 4년, 대학졸업후 실무경력 6년 합격기준",
     ["실황예보", "단기예보", "중?장기예보", "산업기상예보 및 그 응용에 관한 사항"], []),
    # '-' 없이 '실기 :' (가구제작산업기사)
    ("시험과목 필기 : 가구기획설계, 가구재료, 가구제작 실기 : 가구제작실무 검정방법 필기 : 객관식 60문항(90분)",
     ["가구기획설계", "가구재료", "가구제작"], ["가구제작실무"]),
    # ※ 안내문의 '필기시험 : 미시행'은 과목이 아니다 (교통산업기사)
    ("시험과목 - 필기 : 1.교통운영 2.교통계획3.교통안전 4.교통시설 - 실기 : 교통운영 및 관리 ※ [2026년 시험 시행 일정 관련] "
     "필기시험 격년 시행(단, 실기시험은 매년 시행) - 필기시험 : 미시행 - 실기시험 : 시행 검정방법",
     ["교통운영", "교통계획", "교통안전", "교통시설"], ["교통운영 및 관리"]),
])
def test_subjects_real_variants(how, written, practical):
    assert _how(how) == {"written": written, "practical": practical}


# 실제 응답(2026-10-18, apis.data.go.kr에 키 없이 호출)
GATEWAY_ERROR = (FIX / "qnet_gateway_error.xml").read_text(encoding="utf-8")


def test_gateway_error_is_not_an_empty_result():
    # 공공데이터포털 게이트웨이 오류(키 없음·만료·한도 초과)는 resultCode 없이 온다.
    # 빈 결과로 읽으면 일정 파일이 []로 덮이고, 다음 적재에서 그 연도 회차가 지워진다
    with pytest.raises(QnetError, match="20") as e:
        parse_schedule(GATEWAY_ERROR)
    assert e.value.fatal and not e.value.retryable


def test_key_or_limit_error_is_fatal_but_transient_is_not():
    with pytest.raises(QnetError) as e:
        parse_schedule((FIX / "qnet_error.xml").read_text())       # resultCode 22 — 일일 한도
    assert e.value.fatal
    with pytest.raises(QnetError) as e:
        parse_schedule('<response><header><resultCode>99</resultCode><resultMsg>x</resultMsg></header></response>')
    assert not e.value.fatal


def test_error_response_does_not_replace_saved_raw(tmp_path, monkeypatch):
    import io
    from datetime import date
    from pipeline.sources import qnet
    ok = (FIX / "qnet_trade_2290.xml").read_text(encoding="utf-8")
    saved = tmp_path / f"info_2290_{date.today():%Y%m%d}.xml"
    saved.write_text(ok, encoding="utf-8")
    monkeypatch.setenv("DATA_GO_KR_KEY", "k")
    monkeypatch.setattr(qnet.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(GATEWAY_ERROR.encode()))
    assert qnet.fetch(qnet.INFO_URL, {"jmCd": "2290"}, tmp_path, "info_2290") == GATEWAY_ERROR
    assert saved.read_text(encoding="utf-8") == ok                 # 같은 날 받은 정상 원문은 그대로
    assert (tmp_path / f"info_2290_{date.today():%Y%m%d}_error.xml").read_text(encoding="utf-8") == GATEWAY_ERROR


# 다른 종목 취득방법에 실제로 나오는 구분 표기 — `실기(복합형) :`(1540 수산제조기사), `실기('18년도부터 적용):`(3380 전기기능장)
@pytest.mark.parametrize("how, written, practical", [
    ("시험과목 - 필기 : 수산가공학, 수산화학 - 실기(복합형) : 수산제조 실무 검정방법", ["수산가공학", "수산화학"], ["수산제조 실무"]),
    ("시험과목 - 필기 : 전기이론, 전기기기 - 실기('18년도부터 적용): 전기에 관한 실무 검정방법",
     ["전기이론", "전기기기"], ["전기에 관한 실무"]),
    ("시험과목 - 필기 : 전기이론, 전기기기 - 실기과목 : 전기설비 실무 검정방법", ["전기이론", "전기기기"], ["전기설비 실무"]),
    ("시험과목:필기 : 전기이론, 전기기기 - 실기 : 전기설비 실무", ["전기이론", "전기기기"], ["전기설비 실무"]),
    # ※ 안내는 그 구분 본문만 끝낸다 — 뒤의 실기를 버리지 않는다
    ("시험과목 - 필기 : 전기이론, 전기기기 ※ 2027년부터 과목 개편 - 실기 : 전기설비 실무 검정방법",
     ["전기이론", "전기기기"], ["전기설비 실무"]),
])
def test_subjects_label_variants(how, written, practical):
    assert _how(how) == {"written": written, "practical": practical}
