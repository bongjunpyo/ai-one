from pipeline.subjects import exam_subjects, manual_terms

INFO = {"qnet-2290": {"name": "정보처리산업기사", "subjects": {"written": ["정보시스템 기반 기술"], "practical": ["정보처리 실무"]}}}
MANUAL = {"_note": "x", "icqa-network": {
    "grade": "2급", "source": {"url": "https://www.icqa.or.kr/cn/page/network"},
    "written": [{"name": "TCP/IP", "items": ["IP Routing", "기본 프로토콜", "기타"]}],
    "practical": [{"name": "실기", "items": ["네트워크 설계·구축"]}]}}


def test_exam_subjects_merges_qnet_and_manual_with_source():
    s = exam_subjects(INFO, MANUAL)
    assert s["qnet-2290"] == {"written": ["정보시스템 기반 기술"], "practical": ["정보처리 실무"], "source": "qnet_info:취득방법"}
    assert s["icqa-network"] == {"written": ["TCP/IP"], "practical": ["실기"],
                                 "source": "manual:https://www.icqa.or.kr/cn/page/network"}


def test_manual_terms_from_items():
    t = manual_terms(MANUAL)
    assert t[("icqa-network", "written", 1)] == ["iprouting", "프로토콜"]   # '기본'은 일반어, '기타'는 버림
    assert t[("icqa-network", "practical", 1)] == ["네트워크설계구축"]


def test_manual_broad_item_does_not_create_link():
    """`시스템 운영 관리` → `시스템`: 넓은 말이라 새 연결 근거가 못 된다 (기준은 links.CRIT_BROAD 한 곳)."""
    from pipeline.links import build_links
    m = {"x": {"source": {"url": "u"}, "written": [{"name": "NOS", "items": ["시스템 운영 관리", "Linux 명령어"]}]}}
    terms = manual_terms(m)[("x", "written", 1)]
    assert terms == ["시스템", "linux명령어"]
    subj = {"x": [{"phase": "written", "ord": 1, "name": "NOS", "terms": terms, "combined": False}]}
    assert build_links({"d": [{"course_id": "d-s", "name": "시스템프로그래밍"}]}, {"d": {"x"}}, subj, {}) == []
