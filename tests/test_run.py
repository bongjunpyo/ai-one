import json

from pipeline.run import main


def _write(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")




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


def test_mjc_faculty_step(tmp_path, monkeypatch):
    from pathlib import Path
    from pipeline.sources import mjc_faculty
    fix = Path(__file__).parent / "fixtures/mjc"
    pages = [{"code": c, "url": f"u/{c}", "html": "<html/>",
              **mjc_faculty.parse_faculty((fix / f"faculty_{c}.html").read_text(encoding="utf-8"))}
             for c in ("A08", "F02")]
    monkeypatch.setattr(mjc_faculty, "crawl", lambda: pages)          # 네트워크 경계만 대체
    cur = tmp_path / "cur" / "2026" / "advanced"; cur.mkdir(parents=True)
    _write(cur / "mjc-adv-itc.json", {"dept_id": "mjc-adv-itc"})
    units = tmp_path / "units.json"
    _write(units, {"regular": {"itc": ["정보통신공학과"]}, "advanced": {"itc": ["정보통신공학과"]},
                   "contract": {"ai-bigdata": ["AI·빅데이터학과"]}})
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications.json", [])
    out, raw = tmp_path / "depts", tmp_path / "raw"

    main(["mjc-faculty", "--out", str(out), "--raw", str(raw), "--curricula", str(tmp_path / "cur"),
          "--units", str(units), "--dict", str(dicts)])

    prof = json.loads((out / "A08.json").read_text(encoding="utf-8"))
    assert prof["dept_name"] == "정보통신공학과" and "html" not in prof
    assert (raw / "A08.html").exists()
    links = json.loads((out / "_links.json").read_text(encoding="utf-8"))
    assert links == {"mjc-adv-itc": "A08"}
