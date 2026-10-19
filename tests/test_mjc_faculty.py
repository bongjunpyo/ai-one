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


def test_load_raw_pages(tmp_path):
    from pipeline.sources import mjc_faculty
    (tmp_path / "A08.html").write_text((FIX / "faculty_A08.html").read_text(encoding="utf-8"), encoding="utf-8")
    pages = mjc_faculty.load_raw(tmp_path)
    assert [(p["code"], p["dept_name"]) for p in pages] == [("A08", "정보통신공학과")]
    assert pages[0]["url"].endswith("facultyType=A08&facultyContent=01") and "html" in pages[0]


def test_commas_inside_parentheses_not_split():
    from pipeline.sources.mjc_faculty import _split_list
    assert _split_list(["드론 조종자 자격증(1종, 2종, 3종, 4종) 조종자, 정보처리기능사"]) == \
        ["드론 조종자 자격증(1종, 2종, 3종, 4종) 조종자", "정보처리기능사"]


def test_colon_inside_parens_is_not_a_prefix():
    from pipeline.sources.mjc_faculty import _split_list
    assert _split_list(["초경량무인비행장치(멀티콥터: 1종, 2종) 조종자, 지도제작기능사 등"]) == \
        ["초경량무인비행장치(멀티콥터: 1종, 2종) 조종자", "지도제작기능사"]


def test_category_label_and_period_separated_items():
    from pipeline.sources.mjc_faculty import _split_list
    assert _split_list(["(국가자격증) 지도제작기능사", "(민간자격증) 드론교육지도자. 드론항공촬영 전문가, 드론농업방제사 등"]) == \
        ["지도제작기능사", "드론교육지도자", "드론항공촬영 전문가", "드론농업방제사"]


def test_short_latin_fragments_rejoin_previous():
    from pipeline.sources.mjc_faculty import _split_list
    assert _split_list(["• 서비스경영자격(SMAT) Module A, B, C", "• CS리더스 관리사 자격증"]) == \
        ["서비스경영자격(SMAT) Module A, B, C", "CS리더스 관리사 자격증"]


def test_label_with_parens_before_colon():
    from pipeline.sources.mjc_faculty import _split_list
    assert _split_list(["졸업 시 취득 가능 자격증(교육과정 이수 시) : 토목산업기사"]) == ["토목산업기사"]


def test_inline_note_cut():
    from pipeline.sources.mjc_faculty import _split_list
    assert _split_list(["GAIQ (Google Analytics)※ 본과 관련 분야의 취업은 포트폴리오가 일반적이다."]) == ["GAIQ (Google Analytics)"]


def test_prose_sentences_go_to_note():
    from pipeline.sources.mjc_faculty import split_certificates
    items, notes = split_certificates(["통신 분야의 산업기사를 재학 중 혹은 졸업 후에 취득할 수 있습니다, 정보처리산업기사"])
    assert items == ["정보처리산업기사"]
    assert notes == ["통신 분야의 산업기사를 재학 중 혹은 졸업 후에 취득할 수 있습니다"]


def test_page_ends_at_tab_bar():
    # 마지막 절 뒤 탭(교수진소개)·학과 목록·주소 꼬리말은 절 내용이 아니다 (실제 페이지 구조)
    html = ('<h1 class="section_tit">X과</h1>'
            '<h2 class="tiH2_type">교육활동 및 진로</h2><p class="conPara_type01">빅데이터 전문기업</p>'
            '<h2 class="tiH2_type">참여산업체(변경 가능)</h2><p class="conPara_type01">㈜가나, 하이온넷㈜</p>'
            '<h3 class="tit_2"><a href="#">교수진소개</a></h3><ul><li>교과안내</li><li>컴퓨터공학과</li></ul>'
            '<p>우)03656 서울특별시 서대문구 가좌로 134 Copyright 2014 MYONGJI College</p>')
    d = parse_faculty(html)
    assert d["partners"] == ["㈜가나", "하이온넷㈜"]
    assert d["careers_text"] == "빅데이터 전문기업"


def test_last_section_careers_ends_at_tab_bar():
    html = ('<h1 class="section_tit">X과</h1>'
            '<h2 class="tiH2_type">교육활동 및 진로</h2><p class="conPara_type01">방송국, 화장품 회사</p>'
            '<h3 class="tit_2"><a href="#">교수진소개</a></h3><p>하단 정보 대학정보공시</p>')
    assert parse_faculty(html)["careers_text"] == "방송국, 화장품 회사"


def test_list_inside_prose_paragraph():
    # 전자공학과(A06) 원문 — 문장으로 쓴 안내: 나열(`종류로는 A, B 등`)만 항목, 문장은 메모
    from pipeline.sources.mjc_faculty import split_certificates
    para = ("한국산업인력공단의 국가기술자격 검정시험을 통하여 전자, 정보처리, 통신 분야의 산업기사 국가기술자격증을 "
            "재학 중 혹은 졸업 후에 취득할 수 있습니다. 자격증의 종류로는 사무자동화산업기사, 전자산업기사, 정보처리산업기사, "
            "정보통신산업기사, 반도체커스텀레이아웃산업기사, 무선설비산업기사, 전파전자통신산업기사, 통신선로산업기사 등 컴퓨터, "
            "정보통신 분야와 전자기기 및 이를 응용한 정보기술 분야에 관련된 산업기사가 있습니다. 아울러 컴퓨터 네트워크 분야의 "
            "국제공인자격인 CCNA/P(Cisco Certified Network Associate/Professional) 취득이 가능합니다.")
    items, notes = split_certificates([para])
    assert items == ["사무자동화산업기사", "전자산업기사", "정보처리산업기사", "정보통신산업기사",
                     "반도체커스텀레이아웃산업기사", "무선설비산업기사", "전파전자통신산업기사", "통신선로산업기사"]
    assert len(notes) == 3 and notes[0].startswith("한국산업인력공단의") and notes[0].endswith("취득할 수 있습니다")


def test_bracketed_notice_after_list_is_a_note():
    # 보건의료정보과(D09) 원문 — 목록 뒤 `[유의사항: …바랍니다. - …]`는 메모, 앞 목록은 그대로
    from pipeline.sources.mjc_faculty import split_certificates
    line = ("보건교육사, 병원행정사, 정보처리산업기사, 사무자동화산업기사, 컴퓨터/전산/인터넷 관련 자격증 등 [ 유의사항 : "
            "국시원에서 실시하고 있는 보건의료정보관리사 의 경우 2022년 3월 입학(편입)생까지 응시자격 이 주어지게 되며 "
            "이후 2022년 2학기 편입생 과 2023년 신입생부터는 응시자격이 제한 됨을 유의 하시기 바랍니다. - 국시원 별도 안내 없음 ]")
    items, notes = split_certificates([line])
    assert items == ["보건교육사", "병원행정사", "정보처리산업기사", "사무자동화산업기사", "컴퓨터/전산/인터넷 관련 자격증"]
    assert len(notes) == 1 and notes[0].startswith("유의사항 : 국시원에서") and notes[0].endswith("별도 안내 없음")


def test_closing_prose_line_does_not_swallow_the_list():
    # 컴퓨터그래픽디자인과(D03) 실제 줄에서 맺음말 앞 `*`만 뺀 것 — 맺음말 한 줄이 목록 전체를 메모로 만들면 안 된다
    from pipeline.sources.mjc_faculty import split_certificates
    lines = ["시각디자인산업기사, 컬러리스트산업기사, 멀티미디어콘텐츠제작전문가, 컴퓨터그래픽스운용기능사, 전자출판기능사, "
             "웹디자인기능사, AI 프롬프트전문가",
             "최근 본과의 관련 분야의 취업은 자격증 소유의 유무보다는 포트폴리오를 통한 수습 과정을 거쳐 디자이너로서의 "
             "실체적 능력을 검증하여 취업하는 형태가 일반적이다."]
    items, notes = split_certificates(lines)
    assert items == ["시각디자인산업기사", "컬러리스트산업기사", "멀티미디어콘텐츠제작전문가", "컴퓨터그래픽스운용기능사",
                     "전자출판기능사", "웹디자인기능사", "AI 프롬프트전문가"]
    assert notes == [lines[1].rstrip(".")]


def test_list_lines_then_prose_line():
    from pipeline.sources.mjc_faculty import split_certificates
    assert split_certificates(["정보처리기사", "전자계산기조직응용기사", "기타 다양한 자격증 취득이 가능합니다"]) == \
        (["정보처리기사", "전자계산기조직응용기사"], ["기타 다양한 자격증 취득이 가능합니다"])


def test_partners_with_closing_sentence_or_name_ending_in_da():
    from pipeline.sources.mjc_faculty import _split_list
    assert _split_list(["㈜가나소프트, ㈜마바테크", "이 외 다수 기업과 산학협력을 맺고 있습니다."]) == ["㈜가나소프트", "㈜마바테크"]
    assert _split_list(["㈜가나소프트, ㈜마바테크, ㈜우리다"]) == ["㈜가나소프트", "㈜마바테크", "㈜우리다"]   # 회사명 끝 `다`는 문장이 아니다


def test_period_inside_parentheses_is_not_a_sentence_end():
    from pipeline.sources.mjc_faculty import split_certificates
    assert split_certificates(["사회복지사 2급(학점 이수 시 취득 가능합니다. 실습 필수), 보육교사 2급"]) == \
        (["사회복지사 2급(학점 이수 시 취득 가능합니다. 실습 필수)", "보육교사 2급"], [])
