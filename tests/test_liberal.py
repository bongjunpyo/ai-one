"""명지 교양 교육과정표(PDF) · 교양 교과목 소개 → 교양 과목 (DATA-05)."""
from pathlib import Path

import pytest

from pipeline import liberal as lib

FIX = Path(__file__).parent / "fixtures" / "mjc"
UNITS = {"regular": {"itc": ["정보통신공학과"], "cs": ["컴퓨터공학과"], "jijuk": ["지적공간정보학과"],
                     "뷰티매니지먼트과스킨케어메디컬코스메": ["스킨케어.메디컬코스메틱전공"],
                     "뷰티매니지먼트과헤어디자인전공": ["뷰티매니지먼트과헤어디자인전공"]},
         "advanced": {"cs": ["컴퓨터공학과"]}}
ALIASES = {"regular": {"지적과": ["jijuk"],
                       "뷰티매니지먼트과(헤어디자인전공, 스킨케어전공)": ["뷰티매니지먼트과헤어디자인전공",
                                                                "뷰티매니지먼트과스킨케어메디컬코스메"]}}


def by_name(courses, name, dept=None):
    return next(c for c in courses if c["name"] == name and c["dept"] == dept)


# ── 표 읽기 ───────────────────────────────────────────────

def test_2026_pdf_rows_against_its_subtotals():
    """표 아래 소계 글자는 「132개 교과목(교양74개, 학과58개)」 + 전공심화 11인데 실제 공통 교양 행은 75개(모두 다른 과목) —
    학교 표의 소계가 하나 적다. 행은 다 읽고 차이는 이슈로 남긴다."""
    courses, issues = lib.parse_pdf(FIX / "liberal_2026.pdf", 2026)
    assert issues == ["rows 144 != subtotal 143"]
    regular = [c for c in courses if c["program"] == "regular"]
    common = [c for c in regular if c["dept"] is None]
    assert len(regular) == 133 and len(common) == 75 and len({c["name"] for c in common}) == 75
    assert len([c for c in courses if c["program"] == "advanced"]) == 11


def test_2026_common_course_fields():
    courses, _ = lib.parse_pdf(FIX / "liberal_2026.pdf", 2026)
    c = by_name(courses, "의사소통능력")
    assert {k: c[k] for k in ("program", "grade", "kind", "credits", "semester", "offered_semesters",
                              "theory_hours", "practice_hours", "ncs", "remote")} == {
        "program": "regular", "grade": None, "kind": "교양과정", "credits": 2, "semester": 1,
        "offered_semesters": [1, 2], "theory_hours": 2, "practice_hours": 0, "ncs": True, "remote": True}
    assert c["competencies"] == {"year": 2026, "core": ["소통과협력"], "sub": [], "basic_skills": ["의사소통능력"],
                                 "area": "E(기초문해)"}


def test_2026_dept_course_has_grade_and_semester():
    courses, _ = lib.parse_pdf(FIX / "liberal_2026.pdf", 2026)
    c = by_name(courses, "IT직업윤리", "컴퓨터공학과")
    assert (c["grade"], c["semester"], c["offered_semesters"], c["credits"]) == (3, 1, [1], 2)
    assert c["competencies"]["basic_skills"] == ["직업윤리"] and c["competencies"]["area"] is None
    beauty = by_name(courses, "뷰티매너교육", "뷰티매니지먼트과스킨케어.메디컬코스메틱전공")   # 셀 안 줄바꿈은 붙인다
    assert beauty["grade"] == 2


def test_2025_layout_reads_by_header_names():
    """2025 표는 열 구성이 다르다(수업연한 대신 직업기초 열, 핵심역량 4C, 편성체계 BUILD) · 3쪽부터 열이 하나 적다."""
    courses, issues = lib.parse_pdf(FIX / "liberal_2025_changed.pdf", 2025)
    assert issues == []
    assert len(courses) == 162                                       # 소계 88 + 16 + 58 = 합계 162
    exchange = [c for c in courses if c["exchange"]]                 # 구분 「학점교류」 13 — 본과정 공통 교양으로
    assert len(exchange) == 13 and {(c["program"], c["dept"]) for c in exchange} == {("regular", None)}
    assert len([c for c in courses if c["program"] == "contract"]) == 2
    c = by_name(courses, "성경과삶")
    assert (c["kind"], c["credits"], c["grade"]) == ("교양필수", 2, None)
    assert c["competencies"] == {"year": 2025, "core": ["헌신", "의사소통", "전문성"],
                                 "sub": ["가치설정", "대인관계능력", "자기개발능력"], "basic_skills": [], "area": "L"}
    assert by_name(courses, "취업역량과경력개발")["grade"] is None    # 2,3학년 — 한 학년이 아니다
    d = by_name(courses, "비즈니스컴퓨팅", "일본어과")
    assert (d["grade"], d["semester"], d["kind"]) == (1, 1, "핵심역량")
    assert d["competencies"]["basic_skills"] == ["정보능력", "문제해결능력"]


def test_subtotal_mismatch_is_reported():
    header = [["구분", "편성학년", "학과명", "교과목명", "이수구분", "편성학점(합계)", "편성학기"]]
    row = ["본과정", "전체", "교양", "가", "교양과정", "2", "1학기"]
    courses, issues = lib.parse_rows(header + [row, ["", "", "소계", "2개 교과목", "", "", ""]], 2026)
    assert len(courses) == 1 and issues == ["rows 1 != subtotal 2"]


@pytest.mark.parametrize("cell, expected", [
    ("의사소통능력, 대인\n관계능력", ["의사소통능력", "대인관계능력"]),
    ("자기개발능력/\n조직이해능력/", ["자기개발능력", "조직이해능력"]),
    ("창의성, 전문성", ["창의성", "전문성"]),
    ("기술변화 대응력/유연한 사고", ["기술변화대응력", "유연한사고"]),      # 같은 역량이 띄어쓰기만 다르게도 나온다
    ("", []),
])
def test_split_list(cell, expected):
    assert lib.split_list(cell) == expected


@pytest.mark.parametrize("cell, expected", [("1학년", 1), ("3학년", 3), ("전체", None), ("2,3학년", None), ("-", None)])
def test_grade_of(cell, expected):
    assert lib.grade_of(cell) == expected


# ── 학과 · 소개 · 합치기 ──────────────────────────────────

@pytest.mark.parametrize("program, cell, expected", [
    ("regular", "정보통신공학과", ["mjc-itc"]),
    ("regular", "뷰티매니지먼트과스킨케어.메디컬코스메틱전공", ["mjc-뷰티매니지먼트과스킨케어메디컬코스메"]),  # 마지막 줄(전공 이름)로
    ("regular", "지적과", ["mjc-jijuk"]),                                                          # 사람이 정한 별칭
    ("regular", "뷰티매니지먼트과(헤어디자인전공, 스킨케어전공)",
     ["mjc-뷰티매니지먼트과헤어디자인전공", "mjc-뷰티매니지먼트과스킨케어메디컬코스메"]),
    ("advanced", "컴퓨터공학과", ["mjc-adv-cs"]),
    ("regular", "없는학과", None),
])
def test_resolve_depts(program, cell, expected):
    lines = {"뷰티매니지먼트과스킨케어.메디컬코스메틱전공": "뷰티매니지먼트과\n스킨케어.메디컬코스메틱전공"}
    assert lib.resolve_depts("mjc", program, lines.get(cell, cell), UNITS, ALIASES) == expected


def test_intro_page_descriptions():
    intro = lib.parse_intro((FIX / "liberal_intro.html").read_text(encoding="utf-8"))
    assert intro["의사소통능력"]["name_en"] == "Communications Skills"
    assert intro["의사소통능력"]["description"].startswith("업무를 수행함에")
    assert intro["토익청취lc"]["name"] == "토익청취(L/C)" and intro["토익청취lc"]["name_en"] == "TOEIC Listening"
    assert intro["ai인간그리고사회"]["name_en"] == "AI, Humans, and Society"
    assert len(intro) == 4


def test_intro_inline_tags_do_not_split_words():
    """설명 글은 글자 모양 태그(span)로 잘게 쪼개져 있다 — 그 자리에 공백을 넣으면 「사 물인터넷」 · 「공부한다 .」가 된다."""
    page = ("<table><tr><th>교과목</th><th>교과목 소개</th></tr>"
            "<tr><th><p><span>사물인터넷</span><span>(IoT)</span></p></th>"
            "<th><p><span>시설인 </span><span>사</span><span>물인터넷을 공부한다</span><span>.&nbsp;</span>"
            "<span>사람</span><span>, 사물</span></p><p>둘째<br>줄</p></th></tr></table>")
    assert lib.parse_intro(page)["사물인터넷"] == {"name": "사물인터넷", "name_en": "IoT",
                                                  "description": "시설인 사물인터넷을 공부한다. 사람, 사물 둘째 줄"}


def _c(name, program="regular", dept=None, grade=None, credits=2, semester=1, **kw):
    return {"name": name, "program": program, "dept": dept, "grade": grade, "kind": "교양과정", "credits": credits,
            "semester": semester, "offered_semesters": [semester], "theory_hours": credits, "practice_hours": 0,
            "ncs": False, "remote": False, "competencies": {}, **kw}


def test_build_unions_sources_of_a_year_later_post_wins():
    early = [_c("가", credits=2), _c("나"), _c("다", dept="없는학과")]
    late = [_c("가", credits=3), _c("라", dept="정보통신공학과", grade=1)]
    intro = {"가": {"name": "가", "name_en": "Ga", "description": "가 설명"}, "마": {"name": "마", "name_en": None,
                                                                                 "description": "안 쓰임"}}
    data, rep = lib.build("mjc", [(2025, early), (2025, late)], intro, UNITS, ALIASES)
    got = {c["name"]: c for c in data["years"]["2025"]}
    assert sorted(got) == ["가", "나", "라"]
    assert got["가"]["credits"] == 3 and got["가"]["description"] == "가 설명" and got["가"]["name_en"] == "Ga"
    assert got["가"]["dept_ids"] is None and got["라"]["dept_ids"] == ["mjc-itc"]
    assert rep["unmatched_depts"] == {"없는학과": ["다"]}
    assert rep["descriptions"] == {"courses_with": 1, "courses_without": 2, "unused": ["마"]}


def test_build_completes_clipped_last_competency():
    """2025 PDF는 칸이 좁아 마지막 항목이 잘려 있다(`정보능` · `글로벌`). 잘림은 칸 끝에서만 생기므로 마지막 항목만 본다.
    뒤에 구분자가 오는 항목(어느 칸에서든 마지막이 아닌 것)은 잘리지 않은 것 — 그 항목들 중 마지막 항목으로 시작하는 것이
    하나뿐일 때만 채우고, 채운 것은 보고서에 남긴다. 아니면 원문 그대로."""
    def comp(sub=(), basic=(), core=()):
        return {"year": 2025, "core": list(core), "sub": list(sub), "basic_skills": list(basic), "area": None}
    courses = [_c("가", competencies=comp(["협업능력", "글로벌역량"], ["정보능력", "자기개발능력"])),
               _c("나", competencies=comp(["글로벌역량", "글로벌"], ["자기개발능력", "정보능"])),
               _c("다", competencies=comp(["조직이해능력", "협업능력", "조직"])),
               _c("라", competencies=comp(core=["헌신", "의사소통", "전문성"])),
               _c("마", competencies=comp(core=["의사소통전문성"])),                # 원본에 구분자가 빠진 칸
               _c("바", competencies=comp(core=["창의성", "의사소통"])),            # 다른 칸에서 온전히 나온 항목 — 그대로
               _c("사", competencies=comp(["공감능력", "공감력", "공감"])),          # 둘로 시작 — 못 정한다
               _c("아", competencies=comp(["조화와표"]))]                           # 어느 것으로도 시작 안 함
    data, rep = lib.build("mjc", [(2025, courses)], {}, UNITS, ALIASES)
    got = {c["name"]: c["competencies"] for c in data["years"]["2025"]}
    assert got["나"]["sub"] == ["글로벌역량"] and got["나"]["basic_skills"] == ["자기개발능력", "정보능력"]
    assert got["다"]["sub"] == ["조직이해능력", "협업능력"]
    assert got["바"]["core"] == ["창의성", "의사소통"] and got["마"]["core"] == ["의사소통전문성"]
    assert got["사"]["sub"] == ["공감능력", "공감력", "공감"] and got["아"]["sub"] == ["조화와표"]
    assert rep["competencies_completed"] == {"sub": {"글로벌": "글로벌역량", "조직": "조직이해능력"},
                                             "basic_skills": {"정보능": "정보능력"}}
    assert courses[1]["competencies"]["sub"] == ["글로벌역량", "글로벌"]          # 받은 과목은 바꾸지 않는다


DATA = {"years": {
    "2025": [dict(_c("공통가", credits=2), dept_ids=None), dict(_c("공통나"), dept_ids=None),
             dict(_c("학과1학년", grade=1), dept_ids=["mjc-itc"])],
    "2026": [dict(_c("공통가", credits=3), dept_ids=None), dict(_c("학과3학년", grade=3, semester=2), dept_ids=["mjc-itc"]),
             dict(_c("심화공통", program="advanced"), dept_ids=None)],
}}


def _cur(entry_year, years=3, program="regular", dept_id="mjc-itc", names=()):
    return {"dept_id": dept_id, "program": program, "entry_year": entry_year, "years": years,
            "courses": [{"name": n, "year": 1, "semester": 1} for n in names]}


def test_assign_common_courses_offered_while_enrolled_latest_year_wins():
    rows, skipped = lib.assign(DATA, _cur(2024))                 # 2024 ~ 2026 재학 → 2025 · 2026 표 둘 다
    got = {r["name"]: r for r in rows}
    assert sorted(got) == ["공통가", "공통나", "학과3학년"] and skipped == []
    assert got["공통가"]["credits"] == 3 and got["공통가"]["year"] is None and got["공통가"]["semester"] is None
    assert got["공통가"]["course_id"] == "mjc-itc-공통가" and got["공통가"]["category"] == "교양"
    assert (got["학과3학년"]["year"], got["학과3학년"]["semester"]) == (3, 2)     # 2026년 3학년 = 2024 입학


def test_assign_window_follows_years_enrolled():
    assert sorted(r["name"] for r in lib.assign(DATA, _cur(2026))[0]) == ["공통가"]            # 2026 표만
    two_year = {r["name"]: r for r in lib.assign(DATA, _cur(2024, years=2))[0]}               # 2024 ~ 2025
    assert sorted(two_year) == ["공통가", "공통나"] and two_year["공통가"]["credits"] == 2
    assert sorted(r["name"] for r in lib.assign(DATA, _cur(2025))[0]) == ["공통가", "공통나", "학과1학년"]


def test_assign_skips_names_already_in_curriculum_and_other_programs():
    rows, skipped = lib.assign(DATA, _cur(2024, names=["공통 나"]))           # 띄어쓰기만 달라도 같은 과목
    assert "공통나" not in {r["name"] for r in rows} and skipped == ["공통나"]
    assert [r["name"] for r in lib.assign(DATA, _cur(2026, years=2, program="advanced", dept_id="mjc-adv-cs"))[0]] \
        == ["심화공통"]



def test_assign_skips_exchange_and_excluded_and_sets_liberal():
    """C43 — 학점교류(다른 대학 개설)와 다른 과정 학생만 듣는 교양(excluded)은 넣지 않는다.
    넣는 교양에는 liberal {mandatory: 이수구분 교양필수, remote: 원격강좌, note: 안내 문구}."""
    data = {"years": {"2026": [
        dict(_c("필수", kind="교양필수", remote=True), dept_ids=None, note=None, excluded=False),
        dict(_c("교류", exchange=True), dept_ids=None, note=None, excluded=False),
        dict(_c("다른과정반"), dept_ids=None, note=None, excluded=True),
        dict(_c("토픽"), dept_ids=None, note="외국인 전용", excluded=False),
        dict(_c("학과교양", grade=1), dept_ids=["mjc-itc"]),                 # 예전 데이터 — note · excluded 없음
    ]}}
    got = {r["name"]: r for r in lib.assign(data, _cur(2026))[0]}
    assert sorted(got) == ["토픽", "필수", "학과교양"]
    assert got["필수"]["liberal"] == {"mandatory": True, "remote": True, "note": None}
    assert got["토픽"]["liberal"] == {"mandatory": False, "remote": False, "note": "외국인 전용"}
    assert got["학과교양"]["liberal"] == {"mandatory": False, "remote": False, "note": None}


def test_build_marks_limits_from_dict():
    """C43 — 사람이 근거와 함께 정한 제외 · 안내(data/dict/mjc_liberal_limits.json)를 과목에 표시한다. 이름은 띄어쓰기 무시."""
    limits = {"courses": {"가": {"exclude": True, "_evidence": "시간표"}, "나 ": {"note": "외국인 전용", "_evidence": "시간표"}}}
    data, rep = lib.build("mjc", [(2025, [_c("가"), _c("나")]), (2026, [_c("나"), _c("다")])], {}, UNITS, ALIASES, limits)
    got = {(y, c["name"]): (c["excluded"], c["note"]) for y, cs in data["years"].items() for c in cs}
    assert got == {("2025", "가"): (True, None), ("2025", "나"): (False, "외국인 전용"),
                   ("2026", "나"): (False, "외국인 전용"), ("2026", "다"): (False, None)}
    assert rep["limits"] == {"excluded": ["가"], "noted": ["나"], "credits": [], "renamed": []}


def test_build_limits_fix_credits_and_name_from_dict():
    """원본 표의 오류를 근거와 함께 바로잡는다 — credits(합계 칸 오기) · name(해마다 표기가 달라 두 과목이 되는 것)."""
    limits = {"courses": {"건축": {"credits": 1, "_evidence": "학기 칸 · 시간표"},
                          "미디어컨텐츠": {"name": "미디어콘텐츠", "_evidence": "같은 과목"}}}
    data, rep = lib.build("mjc", [(2025, [_c("건축", credits=3), _c("미디어콘텐츠", dept="정보통신공학과", grade=1)]),
                                  (2026, [_c("건축", credits=1), _c("미디어컨텐츠", dept="정보통신공학과", grade=2)])],
                          {}, UNITS, ALIASES, limits)
    got = {(y, c["name"]): c["credits"] for y, cs in data["years"].items() for c in cs}
    assert got == {("2025", "건축"): 1, ("2025", "미디어콘텐츠"): 2, ("2026", "건축"): 1, ("2026", "미디어콘텐츠"): 2}
    assert rep["limits"]["credits"] == ["건축"] and rep["limits"]["renamed"] == ["미디어컨텐츠 → 미디어콘텐츠"]


def test_build_adds_timetable_only_courses_of_a_year():
    """교양표가 없는 학년도(2024)에 시간표로만 확인되는 공통 교양 — 그 학년도 행으로 넣는다. 표에 있는 과목이면 표가 이긴다.
    학점은 시간표에 없으면 None, 안내 문구는 파일 것."""
    extra = {"years": {"2024": [{"name": "옛과목", "credits": None, "offered_semesters": [1, 2], "remote": True,
                                 "note": "2024학년도 개설", "_evidence": "시간표"}],
                       "2025": [{"name": "가", "credits": None, "offered_semesters": [1], "remote": False, "note": "x"}]}}
    data, rep = lib.build("mjc", [(2025, [_c("가")])], {}, UNITS, ALIASES, None, extra)
    old = data["years"]["2024"][0]
    assert (old["name"], old["credits"], old["offered_semesters"], old["remote"], old["note"], old["program"], old["dept_ids"],
            old["kind"], old["exchange"]) == ("옛과목", None, [1, 2], True, "2024학년도 개설", "regular", None, "교양과정", False)
    assert [(c["name"], c["credits"], c["note"]) for c in data["years"]["2025"]] == [("가", 2, None)]
    assert rep["timetable_only"] == {"2024": ["옛과목"]}
    got = {r["name"]: r for r in lib.assign(data, _cur(2024, years=2))[0]}
    assert got["옛과목"]["credits"] is None and got["옛과목"]["liberal"] == {"mandatory": False, "remote": True, "note": "2024학년도 개설"}
    assert "옛과목" not in {r["name"] for r in lib.assign(data, _cur(2025))[0]}


def test_assign_open_courses_offered_while_enrolled():
    """통합전공교과(과목코드 T) — 교과과정표 · 교양표에 없어 사람이 확인한 것만. 재학 중 열린 학년도의 것을 일반선택 · 학기 미정으로."""
    data = {"years": {"2026": [{"name": "디자인씽킹", "code": "T00104", "credits": 2, "offered_semesters": [2]},
                               {"name": "있는과목", "code": "T1", "credits": 1, "offered_semesters": [1]}]}}
    rows = lib.assign_open(data, _cur(2024, names=("있는과목",)))
    assert rows == [{"course_id": "mjc-itc-디자인씽킹", "name": "디자인씽킹", "year": None, "semester": None,
                     "offered_semesters": [2], "credits": 2, "category": "일반선택"}]
    assert lib.assign_open(data, _cur(2024, years=2)) == []                  # 2024 ~ 2025 재학 — 2026 개설은 안 넣는다
    assert lib.assign_open(data, _cur(2026, program="advanced")) == []        # 전공심화에는 근거가 없다


def test_assign_open_dept_only_and_same_as():
    """11-17 수강신청 시스템 전체조회 — 학과 전용 통합전공교과는 그 학과에만(dept_ids), 이름만 바뀐 같은 과목(same_as)이 있으면 넣지 않는다."""
    data = {"years": {"2026": [{"name": "전체", "credits": 2, "offered_semesters": [2]},
                               {"name": "학과전용", "credits": 3, "offered_semesters": [2], "dept_ids": ["mjc-itc"]},
                               {"name": "남의학과", "credits": 3, "offered_semesters": [2], "dept_ids": ["mjc-acting"]},
                               {"name": "AI새이름", "credits": 3, "offered_semesters": [2], "same_as": ["옛 이름"]}]}}
    assert [r["name"] for r in lib.assign_open(data, _cur(2026))] == ["AI새이름", "전체", "학과전용"]
    assert [r["name"] for r in lib.assign_open(data, _cur(2026, names=("옛이름",)))] == ["전체", "학과전용"]


def test_build_limits_name_not_in_tables_fails():
    """제한 파일의 과목명이 교양표 어디에도 없으면 멈춘다 — 오타를 조용히 넘기지 않게."""
    with pytest.raises(ValueError, match="없는과목"):
        lib.build("mjc", [(2026, [_c("가")])], {}, UNITS, ALIASES, {"courses": {"없는과목": {"exclude": True}}})


# ── 수집 · 변환 단계 ─────────────────────────────────────

def test_pick_posts_only_liberal_curriculum_tables():
    from pipeline.sources.mjc_liberal import pick_posts
    rows = [{"bbs_mst_idx": "BM1", "data_idx": "BD0000000004", "title": "2026학년도 교양과정 교육과정표 안내"},
            {"bbs_mst_idx": "BM1", "data_idx": "BD0000000003", "title": "2025학년도 교양과정 교육과정표 변경 안내"},
            {"bbs_mst_idx": "BM1", "data_idx": "BD0000000009", "title": "2026학년도 교양 특강 안내"}]
    assert [(p["year"], p["data_idx"]) for p in pick_posts(rows)] == [(2025, "BD0000000003"), (2026, "BD0000000004")]


def test_pick_pdf_skips_unrelated_attachment():
    from pipeline.sources.mjc_liberal import pick_pdf
    atts = [{"attach_idx": "BF3", "filename": "2026학년도 교양과정 교육과정표 안내.pdf"},
            {"attach_idx": "BF9", "filename": "2014학년도 정시모집 추가안내.hwp"}]
    assert pick_pdf(atts)["attach_idx"] == "BF3"
    assert pick_pdf(atts[1:]) is None


def test_run_converts_raw_files_to_data(tmp_path):
    import json
    import shutil

    from pipeline import run
    raw, out = tmp_path / "raw", tmp_path / "out"
    raw.mkdir()
    shutil.copy(FIX / "liberal_2026.pdf", raw / "2026_BD0000000004.pdf")
    shutil.copy(FIX / "liberal_2025_changed.pdf", raw / "2025_BD0000000003.pdf")
    shutil.copy(FIX / "liberal_intro.html", raw / "intro.html")
    posts = [{"year": y, "data_idx": d, "title": f"{y}학년도 교양과정 교육과정표", "file": f"{y}_{d}.pdf", "sha256": "x"}
             for y, d in ((2026, "BD0000000004"), (2025, "BD0000000003"))]
    (raw / "manifest.json").write_text(json.dumps({"posts": posts, "intro": {"file": "intro.html", "sha256": "y"}}),
                                       encoding="utf-8")
    run.main(["mjc-liberal", "--raw", str(raw), "--out", str(out)])
    data = json.loads((out / "mjc.json").read_text(encoding="utf-8"))
    rep = json.loads((out / "_report_mjc.json").read_text(encoding="utf-8"))
    assert [s["data_idx"] for s in data["sources"]["posts"]] == ["BD0000000003", "BD0000000004"]
    itc = sorted(c["name"] for c in data["years"]["2026"] if c["dept_ids"] == ["mjc-itc"])
    assert itc == ["IT문제해결능력", "IT의사소통능력", "기술변화대응력"]
    # 교육과정 학과 이름 어디에도 없는 두 이름 — 근거를 대조해 jp 확인(11-04) 뒤 별칭 파일에 넣었다(_evidence)
    assert rep["unmatched_depts"] == {}
    adv = sorted((c["name"], c["grade"], c["semester"]) for c in data["years"]["2025"] if c["dept_ids"] == ["mjc-adv-enter"])
    assert adv == [("글로벌트렌드", 2, 2), ("대인관계능력", 1, 1), ("브랜드메이킹", 1, 2)]
    cse = [(c["name"], c["grade"], c["semester"]) for c in data["years"]["2025"] if c["dept_ids"] == ["mjc-cse"]]
    assert cse == [("정보역량강화코딩기초", 1, 1)]
    assert rep["excluded_rows"] == 2                                        # 계약학과 2행은 서비스 밖
    assert rep["files"]["2026_BD0000000004.pdf"]["issues"] == ["rows 144 != subtotal 143"]
    c = next(c for c in data["years"]["2026"] if c["name"] == "의사소통능력")
    assert c["description"].startswith("업무를 수행함에") and c["name_en"] == "Communications Skills"
    d = next(c for c in data["years"]["2025"] if c["name"] == "디지털리터러시")       # 원문 셀 끝 「정보능」
    assert d["competencies"]["basic_skills"] == ["자기개발능력", "기술능력", "수리능력", "정보능력"]
    assert rep["competencies_completed"]["basic_skills"] == {"정보능": "정보능력"}
    assert "core" not in rep["competencies_completed"]                       # 「의사소통」은 그대로
    assert "정보능" not in rep["non_ncs_basic_skills"]
    # C43 — data/dict/mjc_liberal_limits.json: 2026 시간표에 [외국인요양보호사] 반만 → 제외 · [외국인전용] · 생활영어 폐강 → 안내
    by = {(y, c["name"]): c for y, cs in data["years"].items() for c in cs}
    assert by[("2026", "컴퓨터활용기초")]["excluded"] is True
    assert by[("2026", "TOPIK한국어활용")]["note"] == "외국인 전용"
    assert by[("2026", "생활영어")]["note"].startswith("2026학년도 1 · 2학기 폐강")
    # C45 ⑤ — 묶음 등록명(AI·DX 활용능력 · 일상과함께하는교양건축 · 생활중국어 Ⅰ · Ⅱ)은 묶이는 1학점 과목 12개에 안내 문구로
    cells = ["53개아이디어로읽는교양건축", "교양건축과문화", "교양건축과안목", "교양건축학개론",
             "AI·DX데이터로보는세상", "AI·DX딥러닝,뇌를닮은알고리즘", "AI·DX생성형인공지능과나의일상", "AI·DX인공지능,처음만나다",
             "AI활용기초중국어", "생활속중국어표현법", "스마트중국어회화", "테마중국어"]
    for n, bundle in zip(cells, ["일상과함께하는교양건축"] * 4 + ["AI·DX 활용능력"] * 4 + ["생활중국어"] * 4):
        c = by[("2026", n)]
        assert c["credits"] == 1 and c["note"] == (f"수강신청 묶음 이름 「{bundle}Ⅰ」(2과목 · 2학점) · 「{bundle}Ⅱ」(3과목 · 3학점)"
                                                   " — 들은 1학점 과목에 체크"), n
    assert by[("2025", "AI·DX 데이터로보는세상")]["note"] == by[("2026", "AI·DX데이터로보는세상")]["note"]
    assert not any("메타모포시스" in (c["note"] or "") for c in by.values())      # 7과목이 확인되지 않아 붙이지 않는다
    other = ["TOPIK한국어활용", "디자인과기술의융합", "디자인과생활", "생성형AI와스마트한대학생활",
             "생활속심리와학습이야기", "생활영어", "스포츠로보는세상", "액션!ESG라이프", "헬시뷰티플레져"]
    ai25 = ["AI·DX 데이터로보는세상", "AI·DX 딥러닝,뇌를닮은알고리즘", "AI·DX 생성형인공지능과나의일상", "AI·DX 인공지능,처음만나다"]
    assert rep["limits"] == {"excluded": ["컴퓨터활용기초"], "noted": sorted(other + cells + ai25),   # 2025 표는 띄어 쓴 이름
                             "credits": ["교양건축과문화", "교양건축과안목"],
                             "renamed": ["중국미디어컨텐츠를통한협업능력 → 중국미디어콘텐츠를통한협업능력"]}
