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


def test_qnet_info_step(tmp_path, monkeypatch):
    from pathlib import Path
    from pipeline.sources import qnet
    fix = Path(__file__).parent / "fixtures"
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications_qnet.json", [
        {"cert_id": "qnet-7796", "name": "컴퓨터그래픽기능사", "qnet_jmcd": "7796", "source": "qnet_tech"},
        {"cert_id": "qnet-9999", "name": "예시전문자격", "qnet_jmcd": "9999", "source": "qnet_prof"}])
    calls = []
    monkeypatch.setattr(qnet, "fetch", lambda url, params, raw, tag, **kw: calls.append(params["jmCd"]) or
                        (fix / f"qnet_trade_{params['jmCd']}.xml").read_text(encoding="utf-8"))
    monkeypatch.setattr(qnet, "INFO_DELAY", 0)
    out = tmp_path / "exam"

    main(["qnet-info", "--dict", str(dicts), "--out", str(out)])

    assert calls == ["7796"]                                      # 기술자격만
    info = json.loads((out / "qnet_info.json").read_text(encoding="utf-8"))
    assert info["qnet-7796"]["subjects"]["written"] == ["시각디자인일반", "컴퓨터그래픽"]
    aliases = json.loads((dicts / "certifications_qnet_aliases.json").read_text(encoding="utf-8"))
    assert aliases == [{"cert_id": "qnet-7796", "aliases": ["컴퓨터그래픽스운용기능사"], "basis": "qnet_info_text"}]


def test_qnet_schedule_certs_step(tmp_path, monkeypatch):
    from pathlib import Path
    from pipeline.sources import qnet
    fix = Path(__file__).parent / "fixtures"
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications_qnet.json", [{"cert_id": "qnet-2290", "name": "정보처리산업기사", "qnet_jmcd": "2290"}])
    depts = tmp_path / "depts"; depts.mkdir()
    _write(depts / "A08.json", {"code": "A08", "certificates": ["정보처리 산업기사", "모름"]})
    seen = []
    monkeypatch.setattr(qnet, "fetch", lambda url, params, raw, tag, **kw: seen.append(params["jmCd"]) or
                        (fix / "qnet_schedule.xml").read_text(encoding="utf-8"))
    monkeypatch.setattr(qnet, "INFO_DELAY", 0)
    out = tmp_path / "exam"

    main(["qnet-schedule-certs", "--year", "2027", "--dict", str(dicts), "--depts", str(depts), "--out", str(out)])

    assert seen == ["2290"]
    by_cert = json.loads((out / "qnet_schedule_2027_by_cert.json").read_text(encoding="utf-8"))
    assert by_cert["qnet-2290"][0]["written_reg"] == ["2027-01-13", "2027-01-16"]


def test_links_step(tmp_path):
    cur = tmp_path / "cur" / "2026" / "regular"; cur.mkdir(parents=True)
    _write(cur / "mjc-itc.json", {"dept_id": "mjc-itc", "entry_year": 2026, "courses": [
        {"course_id": "mjc-itc-데이터베이스", "name": "데이터베이스"}, {"course_id": "mjc-itc-운영체제", "name": "운영체제"}]})
    depts = tmp_path / "depts"; depts.mkdir()
    _write(depts / "A08.json", {"code": "A08", "certificates": ["정보처리 산업기사"]})
    _write(depts / "_links.json", {"mjc-itc": "A08"})
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications_qnet.json", [{"cert_id": "qnet-2290", "name": "정보처리산업기사"}])
    _write(dicts / "subject_keywords.json", {"qnet-2290": {
        "written:정보시스템 기반 기술": {"core": ["운영체제"], "support": [], "exclude": []}}})
    exam = tmp_path / "exam"; exam.mkdir()
    _write(exam / "qnet_info.json", {"qnet-2290": {"subjects": {
        "written": ["정보시스템 기반 기술", "프로그래밍언어 활용", "데이터베이스 활용"], "practical": []}}})
    out = tmp_path / "links"

    main(["links", "--curricula", str(tmp_path / "cur"), "--depts", str(depts), "--dict", str(dicts),
          "--exam", str(exam), "--out", str(out)])

    links = json.loads((out / "mjc_course_subject_links.json").read_text(encoding="utf-8"))
    assert {(l["course_id"], l["subject"], l["strength"]) for l in links} == {
        ("mjc-itc-운영체제", "written:1", "core"), ("mjc-itc-데이터베이스", "written:3", "support")}
    rep = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert rep["by_pair"] == [{"dept_id": "mjc-itc", "cert_id": "qnet-2290", "subjects": 3, "covered": 2}]


def test_qnet_criteria_step(tmp_path):
    import shutil
    from pathlib import Path
    raw = tmp_path / "criteria"; raw.mkdir()
    shutil.copy(Path(__file__).parent / "fixtures/qnet_criteria_2290.pdf", raw / "정보처리산업기사_2025-2027.pdf")
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications_qnet.json", [{"cert_id": "qnet-2290", "name": "정보처리산업기사"}])
    out = tmp_path / "exam"

    main(["qnet-criteria", "--raw", str(raw), "--dict", str(dicts), "--out", str(out)])

    c = json.loads((out / "qnet_criteria.json").read_text(encoding="utf-8"))
    v = c["qnet-2290"][0]
    assert v["period"] == ["2025-01-01", "2027-12-31"] and len(v["written"]) == 3
