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
