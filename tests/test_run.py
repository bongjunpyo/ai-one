import json

from pipeline.run import main


def _write(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def test_depts_step_writes_prefixed_files_and_report(tmp_path):
    src = tmp_path / "src"; src.mkdir()
    _write(src / "itc.json", {"dept_id": "itc", "dept_name": "정보통신공학과", "years": 3,
                              "certificates": ["토익(TOEIC)"],
                              "courses": [{"course_id": "itc-a", "name": "A", "year": 1, "semester": 1,
                                           "credits": 3, "category": "전공", "required": False}]})
    _write(src / "_report.json", [{"dept_id": "itc"}])          # 학과 파일이 아니므로 건너뜀
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications.json", [{"cert_id": "lang-toeic", "name": "TOEIC", "aliases": ["토익"]}])
    out = tmp_path / "out"

    main(["depts", "--school", "mjc", "--entry-year", "2026", "--src", str(src),
          "--out", str(out), "--dict", str(dicts)])

    dept = json.loads((out / "mjc-itc.json").read_text(encoding="utf-8"))
    assert dept["courses"][0]["course_id"] == "mjc-itc-a"
    report = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert report["depts"] == 1 and report["certificates"]["resolved"] == 1


def test_mjc_curricula_step(tmp_path):
    import shutil
    from pathlib import Path
    raw = tmp_path / "raw"; (raw / "2026/regular").mkdir(parents=True)
    shutil.copy(Path(__file__).parent / "fixtures/mjc/2026_regular_정보통신공학과.pdf",
                raw / "2026/regular/정보통신공학과_BF1.pdf")
    (raw / "2026/regular/메모_BF2.hwp").write_bytes(b"x")
    _write(raw / "manifest.json", [
        {"year": 2026, "program": "regular", "unit": "정보통신공학과", "title": "t", "data_idx": "BD1",
         "file": "2026/regular/정보통신공학과_BF1.pdf", "sha256": "a"},
        {"year": 2026, "program": "regular", "unit": "메모", "title": "t2", "data_idx": "BD2",
         "file": "2026/regular/메모_BF2.hwp", "sha256": "b"}])
    units = tmp_path / "units.json"
    _write(units, {"regular": {"itc": ["정보통신공학과"]}, "advanced": {}, "contract": {}})
    out = tmp_path / "cur"

    main(["mjc-curricula", "--raw", str(raw), "--units", str(units), "--out", str(out)])

    cur = json.loads((out / "2026/regular/mjc-itc.json").read_text(encoding="utf-8"))
    assert len(cur["courses"]) == 26
    rep = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert rep["parsed"] == 1
    assert rep["skipped"] == [{"file": "2026/regular/메모_BF2.hwp", "reason": "not pdf"}]
