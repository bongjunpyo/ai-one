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
