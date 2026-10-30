"""수동 자격 사전(data/dict/certifications.json)이 학과 페이지 실제 표기를 해석하는지."""
from pathlib import Path

import pytest

from pipeline.certs import build_index, resolve
from pipeline.run import load_cert_dict

IDX = build_index(load_cert_dict(Path(__file__).resolve().parent.parent / "data" / "dict"))


@pytest.mark.parametrize("raw, cert_id", [
    ("정보통신산업기사", "kca-infocomm-industrial"),
    ("정보보안산업기사", "kca-infosec-industrial"),
    ("네트워크관리사", "icqa-network"),
    ("Cisco CCNA", "vendor-cisco-ccna"),
    ("OCJP(Oracle Certified Java Programmer)", "vendor-oracle-java"),
    ("OJCP", "vendor-oracle-java"),
    ("MOS(Microsoft Office Specialist)", "vendor-ms-mos"),
    ("PC 정비사", "icqa-pc"),
    ("2급 생활스포츠지도사", "kspo-sports-instructor-2"),
    ("JPT 공인외국어 자격증", "lang-jpt"),
    ("전산회계", "kacpta-accounting"),
    ("전산회계운용사", "korcham-accounting"),     # 다른 자격 — 섞이면 안 됨
])
def test_real_strings_resolve(raw, cert_id):
    from pipeline.certs import resolve_many
    assert resolve(raw, IDX) == cert_id
    assert resolve_many(raw, IDX) == [cert_id]        # 적재 · 학과 카드는 resolve_many를 쓴다


def test_every_entry_declares_issuer_check():
    entries = [e for e in load_cert_dict(Path(__file__).resolve().parent.parent / "data" / "dict")
               if e.get("name") and not e["cert_id"].startswith("qnet-")]
    assert all("issuer_checked" in e for e in entries)


@pytest.mark.parametrize("raw, cert_id", [
    ("사회복지사 2급 자격증", "mohw-social-worker-2"),
    ("보육교사 2급 자격증", "mohw-childcare-teacher-2"),
    ("유치원 정교사 2급 자격증", "moe-kindergarten-teacher-2"),
    ("건강가정사 자격 이수", "mogef-family-counselor"),
    ("평생교육사 2급", "moe-lifelong-educator-2"),
    ("통신선로산업기사", "kca-line-industrial"),
    ("리눅스 마스터", "kait-linux"),
])
def test_coursework_and_other_national(raw, cert_id):
    from pipeline.certs import resolve_many
    assert resolve_many(raw, IDX) == [cert_id]


def test_coursework_kind():
    e = {x["cert_id"]: x for x in load_cert_dict(Path(__file__).resolve().parent.parent / "data" / "dict")}
    assert e["mohw-social-worker-2"]["kind"] == "coursework"


@pytest.mark.parametrize("raw, cert_id", [
    ("측량 및 지형정보산업기사", "qnet-2330"),      # 공식명 측량및지형공간정보산업기사
    ("측량 및 지형정보기사", "qnet-1380"),          # 공식명 측량및지형공간정보기사
    ("건설재료기사", "qnet-1750"),                  # 공식명 건설재료시험기사
])
def test_school_page_notation_resolves_to_official_qnet_cert(raw, cert_id):
    """학과 페이지(스마트건설공학과 F01)가 쓰는 표기 ↔ Q-Net 공식 종목명 — 사용자 확정 2026-10-19."""
    from pipeline.certs import resolve_many
    assert resolve_many(raw, IDX) == [cert_id]


@pytest.mark.parametrize("raw, cert_id", [
    ("ADsP", "kdata-adsp"),
    ("데이터분석 준전문가(ADsP)", "kdata-adsp"),
    ("데이터 분석 전문가", "kdata-adp"),
    ("SQLD", "kdata-sqld"),
    ("SQL 개발자", "kdata-sqld"),
    ("SQLP", "kdata-sqlp"),
    ("DAsP", "kdata-dasp"),
    ("데이터아키텍처 전문가", "kdata-dap"),
    ("빅데이터분석기사", "kdata-bigdata"),
    ("빅데이터 분석기사", "kdata-bigdata"),
])
def test_data_certs_resolve(raw, cert_id):
    """한국데이터산업진흥원 데이터자격검정 7종 (jp 10-29 — 데이터분석 자격 전부)."""
    assert resolve(raw, IDX) == cert_id


def test_data_certs_issuer_and_grade():
    e = {x["cert_id"]: x for x in load_cert_dict(Path(__file__).resolve().parent.parent / "data" / "dict")}
    kdata = {k: v for k, v in e.items() if k.startswith("kdata-")}
    assert len(kdata) == 7
    assert {v["issuer"] for v in kdata.values()} == {"한국데이터산업진흥원"}
    assert e["kdata-bigdata"]["source"] == "national_other" and e["kdata-bigdata"]["grade"] == "기사"
    # 시험일정 파일의 옛 시험명에 "국가공인"이 붙은 5종만 국가공인 민간자격, DAsP는 등록 민간자격
    assert {k for k, v in kdata.items() if v["source"] == "private_certified"} == {
        "kdata-adp", "kdata-adsp", "kdata-sqlp", "kdata-sqld", "kdata-dap"}
    assert e["kdata-dasp"]["source"] == "private"
