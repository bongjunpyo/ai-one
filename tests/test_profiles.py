from pipeline.certs import build_index
from pipeline.profiles import cert_report, link_profiles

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
