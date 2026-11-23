from pathlib import Path

from pipeline.sources.mjc_curricula import build_curriculum, dept_id_for

FIX = Path(__file__).parent / "fixtures" / "mjc"
UNITS = {"regular": {"itc": ["정보통신공학과"], "hair": ["뷰티매니지먼트과 헤어디자인전공", "헤어디자인전공"]},
         "advanced": {"itc": ["정보통신공학과"]}}


def test_dept_id_by_program():
    assert dept_id_for("mjc", "regular", "정보통신공학과", UNITS) == ("mjc-itc", True)
    assert dept_id_for("mjc", "advanced", "정보통신공학과", UNITS) == ("mjc-adv-itc", True)


def test_unit_alias_and_spacing_resolve_to_same_slug():
    assert dept_id_for("mjc", "regular", "헤어디자인전공", UNITS) == ("mjc-hair", True)
    assert dept_id_for("mjc", "regular", "뷰티매니지먼트과헤어디자인전공", UNITS) == ("mjc-hair", True)


def test_unmapped_unit_falls_back_and_is_flagged():
    assert dept_id_for("mjc", "contract", "AI콘텐츠융합과", UNITS) == ("mjc-con-ai콘텐츠융합과", False)


def test_build_curriculum_from_real_pdf():
    entry = {"year": 2026, "program": "regular", "unit": "정보통신공학과", "title": "t",
             "data_idx": "BD1", "sha256": "x", "file": "2026/regular/정보통신공학과_BF1.pdf"}
    cur, issues = build_curriculum("mjc", entry, FIX / "2026_regular_정보통신공학과.pdf", UNITS)
    assert issues == []
    assert (cur["dept_id"], cur["entry_year"], cur["program"], cur["years"]) == ("mjc-itc", 2026, "regular", 3)
    assert len(cur["courses"]) == 26
    assert cur["courses"][0]["course_id"] == "mjc-itc-인터넷프로그래밍"
    assert "dept_name" not in cur["courses"][0]          # 학과 정보는 교육과정 수준에만


# ── 원본 교과과정표 오기 바로잡기 (data/dict/mjc_curriculum_fixes.json, 11-16) ──

def _rows():
    return [{"name": "Ensemble II", "year": 1, "semester": 2, "credits": 2},
            {"name": "Ensemble II", "year": 2, "semester": 1, "credits": 2},
            {"name": "Ensemble II", "year": 2, "semester": 2, "credits": 2}]


def _fix(**kw):
    return {"dept_id": "mjc-sileum", "entry_year": 2024, "year": 2, "semester": 1, "name": "Ensemble II",
            "set": {"name": "Ensemble III"}, "_evidence": "e", **kw}


def test_apply_fixes_changes_only_the_matching_row():
    from pipeline.sources.mjc_curricula import apply_fixes
    rows = _rows()
    used = apply_fixes("mjc-sileum", 2024, rows, [_fix(), _fix(entry_year=2025), _fix(dept_id="mjc-itc")])
    assert [r["name"] for r in rows] == ["Ensemble II", "Ensemble III", "Ensemble II"]
    assert used == [0]                                   # 다른 학과 · 다른 입학년도 것은 건드리지 않는다


def test_apply_fixes_sets_credits():
    from pipeline.sources.mjc_curricula import apply_fixes
    rows = _rows()
    apply_fixes("mjc-sileum", 2024, rows, [_fix(year=1, semester=2, set={"credits": 3})])
    assert [r["credits"] for r in rows] == [3, 2, 2]


def test_apply_fixes_stops_when_row_missing_or_field_unknown():
    import pytest
    from pipeline.sources.mjc_curricula import apply_fixes
    with pytest.raises(ValueError, match="Ensemble V"):
        apply_fixes("mjc-sileum", 2024, _rows(), [_fix(name="Ensemble V")])      # 표에 없는 과목
    with pytest.raises(ValueError, match="year"):
        apply_fixes("mjc-sileum", 2024, _rows(), [_fix(set={"year": 3})])        # 이름 · 학점만 고친다


def test_build_curriculum_applies_fixes_before_ids():
    from pipeline.ids import course_slug
    entry = {"year": 2026, "program": "regular", "unit": "정보통신공학과", "title": "t",
             "data_idx": "BD1", "sha256": "x", "file": "2026/regular/정보통신공학과_BF1.pdf"}
    plain, _ = build_curriculum("mjc", entry, FIX / "2026_regular_정보통신공학과.pdf", UNITS)
    c0 = plain["courses"][0]
    fix = {"dept_id": "mjc-itc", "entry_year": 2026, "year": c0["year"], "semester": c0["semester"],
           "name": c0["name"], "set": {"name": "바로잡은이름", "credits": 9}, "_evidence": "e"}
    cur, _ = build_curriculum("mjc", entry, FIX / "2026_regular_정보통신공학과.pdf", UNITS, [fix])
    got = cur["courses"][0]
    assert (got["name"], got["credits"], got["course_id"]) == ("바로잡은이름", 9, "mjc-itc-" + course_slug("바로잡은이름"))
    assert cur["fixes"] == [{"year": c0["year"], "semester": c0["semester"], "name": c0["name"],
                             "set": {"name": "바로잡은이름", "credits": 9}}]
    assert "fixes" not in plain


def test_real_fixes_file_is_applied_to_data():
    """근거가 적힌 3건(5행)이 실제 데이터에 들어가 있다 — 실용음악 Ensemble III · IV, 시창 · 청음 II, 컴퓨터보안 학점."""
    import json
    root = Path(__file__).parent.parent / "data"
    fixes = json.loads((root / "dict/mjc_curriculum_fixes.json").read_text(encoding="utf-8"))["fixes"]
    assert len(fixes) == 5 and all(f["_evidence"] for f in fixes)

    def cur(y, d):
        return json.loads((root / f"curricula/mjc/{y}/regular/{d}.json").read_text(encoding="utf-8"))

    def at(c, y, s):
        return sorted(x["course_id"] for x in c["courses"] if (x["year"], x["semester"]) == (y, s))
    s24, s25, cse = cur(2024, "mjc-sileum"), cur(2025, "mjc-sileum"), cur(2026, "mjc-cse")
    assert "mjc-sileum-ensemble3" in at(s24, 2, 1) and "mjc-sileum-ensemble4" in at(s24, 2, 2)
    ids25 = [x["course_id"] for x in s25["courses"]]
    assert "mjc-sileum-시창〮청음2" in at(s25, 1, 2) and "mjc-sileum-시창〮청음1-2" not in ids25
    cr = {x["name"]: x["credits"] for x in cse["courses"]}
    assert (cr["보안시스템운영 및 실습"], cr["취창업실무"]) == (3, 1)
    assert len(s24["fixes"]) == 2 and len(s25["fixes"]) == 1 and len(cse["fixes"]) == 2
    rep = json.loads((root / "curricula/mjc/_report.json").read_text(encoding="utf-8"))
    assert rep["fixes"] == {"applied": 5, "unused": []}
