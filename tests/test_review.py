from pipeline.review import score

LINKS = [
    {"dept_id": "d", "course_id": "d-a", "cert_id": "c", "subject": "written:1"},
    {"dept_id": "d", "course_id": "d-b", "cert_id": "c", "subject": "written:1"},
    {"dept_id": "d", "course_id": "d-c", "cert_id": "c", "subject": "written:2"},
]
COURSE_NAMES = {"d": {"과목A": "d-a", "과목B": "d-b", "과목C": "d-c", "과목D": "d-d"}}


def test_precision_counts_only_judged_rows():
    verdicts = [{"dept_id": "d", "course_id": "d-a", "cert_id": "c", "subject": "written:1", "verdict": "O"},
                {"dept_id": "d", "course_id": "d-b", "cert_id": "c", "subject": "written:1", "verdict": "X"},
                {"dept_id": "d", "course_id": "d-c", "cert_id": "c", "subject": "written:2", "verdict": "?"}]
    r = score(LINKS, verdicts, [], COURSE_NAMES)
    assert (r["judged"], r["correct"], r["precision"]) == (2, 1, 0.5)


def test_recall_uses_missing_courses():
    verdicts = [{"dept_id": "d", "course_id": "d-a", "cert_id": "c", "subject": "written:1", "verdict": "O"}]
    missing = [{"dept_id": "d", "cert_id": "c", "subject": "written:1", "courses": "과목D, 없는과목"}]
    r = score(LINKS, verdicts, missing, COURSE_NAMES)
    assert r["missing"] == 1 and r["recall"] == 0.5          # 맞은 1 / (맞은 1 + 빠진 1)
    assert r["unknown_course_names"] == ["없는과목"]
    assert {"course_id": "d-d", "cert_id": "c", "subject": "written:1", "verdict": "O", "source": "missing"} \
        in r["confirmed"]


def test_by_dept_breakdown():
    verdicts = [{"dept_id": "d", "course_id": "d-a", "cert_id": "c", "subject": "written:1", "verdict": "O"}]
    assert score(LINKS, verdicts, [], COURSE_NAMES)["by_dept"]["d"]["precision"] == 1.0


def test_ncs_cell_text():
    from pipeline.review import ncs_cell
    assert ncs_cell({}) == "대상 아님"
    assert ncs_cell({"ncs": {"units": ["프로그래밍 언어 활용"], "units_description": [], "talent_mapped": True,
                             "subclass": ["20010202"]}}) == "능력단위: 프로그래밍 언어 활용 / 세분류 일치"
    assert ncs_cell({"ncs": {"units": [], "units_description": ["네트워크 프로그래밍 구현"], "talent_mapped": True,
                             "subclass": []}}) == "설명에 능력단위: 네트워크 프로그래밍 구현 / 세분류 불일치"
    assert ncs_cell({"ncs": {"units": [], "units_description": [], "talent_mapped": False, "subclass": []}}) \
        == "유형 사전 없음"


def test_missing_course_counts_for_its_own_dept():
    """두 학과가 같은 시험과목을 공유해도 빠진 과목은 그 행의 학과 몫이다."""
    links = LINKS + [{"dept_id": "e", "course_id": "e-a", "cert_id": "c", "subject": "written:1"}]
    names = {**COURSE_NAMES, "e": {"과목A": "e-a", "과목E": "e-e"}}
    missing = [{"dept_id": "e", "cert_id": "c", "subject": "written:1", "courses": ""},
               {"dept_id": "d", "cert_id": "c", "subject": "written:1", "courses": "과목D"}]
    verdicts = [{"dept_id": "d", "course_id": "d-a", "cert_id": "c", "subject": "written:1", "verdict": "O"}]
    r = score(links, verdicts, missing, names)
    assert r["by_dept"]["d"]["missing"] == 1 and r["by_dept"]["d"]["recall"] == 0.5
    assert r["by_dept"].get("e", {}).get("missing", 0) == 0


def test_missing_skips_already_linked_and_repeated_names():
    verdicts = [{"dept_id": "d", "course_id": "d-a", "cert_id": "c", "subject": "written:1", "verdict": "O"}]
    missing = [{"dept_id": "d", "cert_id": "c", "subject": "written:1", "courses": "과목A, 과목D，과목D"}]
    r = score(LINKS, verdicts, missing, COURSE_NAMES)
    assert r["missing"] == 1                                  # 과목A는 이미 연결, 과목D는 한 번만 (전각 쉼표도 구분자)
    assert r["already_linked_names"] == ["과목A"]


def test_parse_verdict():
    from pipeline.review import parse_verdict
    assert [parse_verdict(v) for v in ("O", "o", " ○ ", 0, "0", "X", "x", "×", "?", None, "")] == \
        ["O", "O", "O", "O", "O", "X", "X", "X", "?", "", ""]
    assert parse_verdict("맞음") is None                      # 알 수 없는 표기 → 따로 보고


def test_make_lists_every_cert_the_dept_recommends(tmp_path):
    """연결이 하나도 없는 자격도 빠진연결에 나와야 재현율을 잴 수 있다 (실제 data/ 사용)."""
    from openpyxl import load_workbook
    from pipeline.review import make
    out = make(["mjc-itc", "mjc-adv-itc"], tmp_path / "r.xlsx")
    rows = list(load_workbook(out, read_only=True)["빠진연결"].iter_rows(min_row=2, values_only=True))
    adv = {str(r[7]) for r in rows if r[0] == "mjc-adv-itc"}
    assert {"kca-infocomm-industrial", "icqa-network", "kait-linux"} <= adv


def test_make_labels_depts_without_prefix_matching(tmp_path):
    """mjc-adv-medinfo 와 mjc-adv-medinfo-care 처럼 id가 앞부분이 같은 학과를 섞지 않는다."""
    from openpyxl import load_workbook
    from pipeline.review import make
    out = make(["mjc-adv-medinfo", "mjc-adv-medinfo-care"], tmp_path / "r.xlsx")
    rows = list(load_workbook(out, read_only=True)["학과과목"].iter_rows(min_row=2, values_only=True))
    care = [r for r in rows if str(r[4]).startswith("mjc-adv-medinfo-care-")]
    assert care and all(r[0] == "mjc-adv-medinfo-care" for r in care)
