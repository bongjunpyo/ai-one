import json
from pathlib import Path

from pipeline.certs import build_index
from pipeline.profiles import cert_report, link_profiles
from pipeline.sources.mjc_curricula import dept_id_for

UNITS = {"regular": {"itc": ["정보통신공학과"], "hair": ["뷰티매니지먼트과 헤어디자인전공"]},
         "advanced": {"itc": ["정보통신공학과"], "beauty": ["뷰티매니지먼트학과"]},
         "contract": {"ai-bigdata": ["AI·빅데이터학과"]},
         "profile_overrides": {"mjc-hair": "뷰티매니지먼트과", "mjc-adv-beauty": "뷰티매니지먼트과"}}
PROFILES = [{"code": "A08", "dept_name": "정보통신공학과"}, {"code": "F02", "dept_name": "AI·빅데이터학과"},
            {"code": "D08", "dept_name": "뷰티매니지먼트과"}]


def test_links():
    links = link_profiles(["mjc-itc", "mjc-adv-itc", "mjc-con-ai-bigdata", "mjc-hair", "mjc-adv-beauty", "mjc-free"],
                          PROFILES, UNITS)
    assert links == {"mjc-itc": "A08", "mjc-adv-itc": "A08", "mjc-con-ai-bigdata": "F02",
                     "mjc-hair": "D08", "mjc-adv-beauty": "D08", "mjc-free": None}


def test_cert_report_counts_unique_strings():
    idx = build_index([{"cert_id": "lang-toeic", "name": "TOEIC", "aliases": ["토익"]}])
    r = cert_report([{"code": "A", "certificates": ["토익(TOEIC)", "모름"]}, {"code": "B", "certificates": ["모름"]}], idx)
    assert (r["unique_strings"], r["resolved"], r["unresolved"]) == (2, 1, 1)
    assert r["unresolved_top"] == [{"raw": "모름", "pages": 2}]


def test_referenced_qnet_certs_unique_sorted():
    from pipeline.profiles import referenced_certs
    idx = build_index([{"cert_id": "qnet-2290", "name": "정보처리산업기사"},
                       {"cert_id": "lang-toeic", "name": "TOEIC"}])
    profiles = [{"certificates": ["정보처리 산업기사", "TOEIC", "모름"]}, {"certificates": ["정보처리산업기사"]}]
    assert referenced_certs(profiles, idx, prefix="qnet-") == ["qnet-2290"]


def test_contract_smart_construction_and_ai_service_are_separate_depts():
    """2024·2025 입학 스마트건설공학과(F01)와 2026 입학 AI융합서비스학과(F07)는 과목이 하나도 겹치지 않아 별도 학과 —
    사용자 확정 2026-10-19 (실제 data/schools/mjc_units.json 사용)."""
    units = json.loads((Path(__file__).parent.parent / "data/schools/mjc_units.json").read_text(encoding="utf-8"))
    assert dept_id_for("mjc", "contract", "스마트건설공학과", units) == ("mjc-con-smart-construction", True)
    assert dept_id_for("mjc", "contract", "AI융합서비스학과", units) == ("mjc-con-ai-service", True)
    profiles = [{"code": "F01", "dept_name": "스마트건설공학과"}, {"code": "F07", "dept_name": "AI융합서비스학과"}]
    assert link_profiles(["mjc-con-smart-construction", "mjc-con-ai-service"], profiles, units) == {
        "mjc-con-smart-construction": "F01", "mjc-con-ai-service": "F07"}


def test_excluded_page_is_decided_by_program_only():
    from pipeline.profiles import is_excluded_page
    units = {"excluded_programs": ["contract"], "excluded": ["mjc-hair"]}
    assert is_excluded_page({"code": "F02"}, units)
    assert not is_excluded_page({"code": "D08"}, units)     # 학과(excluded)만 뺐다고 공유 페이지(profile_overrides)까지 지우지 않는다
    assert not is_excluded_page({"code": "F02"}, {})
