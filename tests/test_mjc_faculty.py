from pathlib import Path

from pipeline.sources.mjc_faculty import parse_faculty

FIX = Path(__file__).parent / "fixtures" / "mjc"


def _p(code):
    return parse_faculty((FIX / f"faculty_{code}.html").read_text(encoding="utf-8"))


def test_standard_page():
    d = _p("A08")
    assert d["dept_name"] == "정보통신공학과"
    assert d["certificates"][:2] == ["정보처리 산업기사", "정보통신 산업기사"]
    assert "웹서버관리사(WSMC)" in d["certificates"] and len(d["certificates"]) == 16
    assert d["careers_text"].startswith("정보통신 관련 산업체")


def test_talent_types_with_bold_job_name():
    t = _p("A08")["talent_types"][0]
    assert t["name"] == "시스템 응용 SW개발 엔지니어"
    assert t["ncs_job"] == "응용소프트웨어 엔지니어링"
    assert t["description"].startswith("컴퓨터 프로그래밍 언어로")


def test_variant_template_and_labels():
    d = _p("D03")
    assert d["certificates"] == ["시각디자인산업기사", "컬러리스트산업기사", "멀티미디어콘텐츠제작전문가",
                                 "컴퓨터그래픽스운용기능사", "전자출판기능사", "웹디자인기능사", "AI 프롬프트전문가"]
    assert [t["name"] for t in d["talent_types"]] == ["브랜드 디자이너", "그래픽 디자이너"]
    assert d["careers_text"].startswith("미디어 디자인 전문회사")


def test_contract_page_prefix_suffix_and_partners():
    d = _p("F02")
    assert d["certificates"][0] == "정보처리산업기사" and d["certificates"][-1] == "정보검색사"
    assert d["talent_types"] == [] and d["talent_text"].startswith("4차 산업에서")
    assert d["partners"][0] == "㈜뉴텍시스템" and len(d["partners"]) == 10


def test_missing_cert_section_is_explicit():
    d = _p("D05")
    assert d["certificates"] == [] and "certificates" in d["missing_sections"]


def test_html_comments_ignored():
    html = '<h1 class="section_tit">X과</h1><!-- <h2 class="tiH2_type">취득 자격증</h2><p>가짜</p> -->'
    assert parse_faculty(html)["certificates"] == []


def test_crawl_skips_missing_codes(monkeypatch):
    import io
    import urllib.error

    from pipeline.sources import mjc_faculty

    page = (FIX / "faculty_A08.html").read_text(encoding="utf-8")

    def fake_urlopen(req, timeout):
        if "A01" in req.full_url:
            return io.BytesIO(page.encode())
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", None, None)

    monkeypatch.setattr(mjc_faculty.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(mjc_faculty, "DELAY", 0)
    found = mjc_faculty.crawl(prefixes="A", numbers=range(1, 3))
    assert [p["code"] for p in found] == ["A01"]


def test_bullet_list_items_kept():
    assert _p("C05")["certificates"] == ["유치원 정교사 2급 자격증", "보육교사 2급 자격증"]
