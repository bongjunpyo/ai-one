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


def _scope_fixture(tmp_path, scope):
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications_qnet.json", [
        {"cert_id": "qnet-2290", "name": "정보처리산업기사", "qnet_jmcd": "2290", "grade": "산업기사"},
        {"cert_id": "qnet-1320", "name": "정보처리기사", "qnet_jmcd": "1320", "grade": "기사"},
        {"cert_id": "qnet-9521", "name": "사회조사분석사2급", "qnet_jmcd": "9521", "grade": "서비스"},
        {"cert_id": "qnet-6921", "name": "전자기기기능사", "qnet_jmcd": "6921", "grade": "기능사"},
        {"cert_id": "qnet-0000", "name": "종목코드 없는 기사", "grade": "기사"}])
    if scope is not None:
        _write(dicts / "qnet_schedule_scope.json", scope)
    depts = tmp_path / "depts"; depts.mkdir()
    _write(depts / "A08.json", {"code": "A08", "certificates": ["정보처리 산업기사"]})
    return dicts, depts


def test_qnet_schedule_certs_scope_adds_grades_and_ids(tmp_path, monkeypatch):
    """DATA-04: 학과 안내 종목 + 범위 파일의 등급 전 종목(기사 — 전공심화) + 지정 종목(사회조사분석사). 기능사는 그대로 학과 안내만."""
    from pathlib import Path
    from pipeline.sources import qnet
    fix = Path(__file__).parent / "fixtures"
    dicts, depts = _scope_fixture(tmp_path, {"grades": {"기사": "전공심화"}, "cert_ids": {"qnet-9521": "데이터분석"}})
    seen = []
    monkeypatch.setattr(qnet, "fetch", lambda url, params, raw, tag, **kw: seen.append(params["jmCd"]) or
                        (fix / "qnet_schedule.xml").read_text(encoding="utf-8"))
    monkeypatch.setattr(qnet, "INFO_DELAY", 0)
    out = tmp_path / "exam"

    main(["qnet-schedule-certs", "--year", "2027", "--dict", str(dicts), "--depts", str(depts), "--out", str(out)])

    assert seen == ["1320", "2290", "9521"]                      # cert_id 순, 종목코드 없는 기사 · 안내 안 한 기능사는 빠짐
    by_cert = json.loads((out / "qnet_schedule_2027_by_cert.json").read_text(encoding="utf-8"))
    assert sorted(by_cert) == ["qnet-1320", "qnet-2290", "qnet-9521"]


def test_qnet_schedule_certs_scope_unknown_id_stops(tmp_path, monkeypatch):
    """범위 파일에 사전에 없는 cert_id를 적으면 조용히 건너뛰지 않고 멈춘다(오타)."""
    import pytest
    from pipeline.sources import qnet
    dicts, depts = _scope_fixture(tmp_path, {"grades": {}, "cert_ids": {"qnet-9999": "오타"}})
    monkeypatch.setattr(qnet, "fetch", lambda *a, **kw: pytest.fail("API를 부르면 안 된다"))
    with pytest.raises(SystemExit, match="qnet-9999"):
        main(["qnet-schedule-certs", "--year", "2027", "--dict", str(dicts), "--depts", str(depts),
              "--out", str(tmp_path / "exam")])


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


def _info_setup(tmp_path, monkeypatch, respond):
    from pathlib import Path
    from pipeline.sources import qnet
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications_qnet.json", [
        {"cert_id": "qnet-7796", "name": "컴퓨터그래픽기능사", "qnet_jmcd": "7796", "source": "qnet_tech"},
        {"cert_id": "qnet-7798", "name": "웹디자인개발기능사", "qnet_jmcd": "7798", "source": "qnet_tech"}])
    prev_alias = [{"cert_id": "qnet-7798", "aliases": ["웹디자인기능사"], "basis": "qnet_info_text"}]
    _write(dicts / "certifications_qnet_aliases.json", prev_alias)
    out = tmp_path / "exam"; out.mkdir()
    prev = {"qnet-7798": {"name": "웹디자인개발기능사", "related_depts": None, "old_names": ["웹디자인기능사"],
                          "subjects": {"written": ["웹페이지구현"], "practical": ["웹디자인 실무작업"]}}}
    _write(out / "qnet_info.json", prev)
    calls = []
    fix = Path(__file__).parent / "fixtures"

    def fetch(url, params, raw, tag, **kw):
        calls.append(params["jmCd"])
        return respond(params["jmCd"], fix)
    monkeypatch.setattr(qnet, "fetch", fetch)
    monkeypatch.setattr(qnet, "INFO_DELAY", 0)
    return dicts, out, prev, prev_alias, calls


def test_qnet_info_keeps_previous_entry_when_one_cert_fails(tmp_path, monkeypatch):
    # 한 종목 호출이 실패해도 그 종목의 이전 값은 남긴다 — 지우면 다음 적재에서 시험과목·연결이 사라진다
    from pipeline.sources import qnet

    def respond(j, fix):
        if j == "7798":
            raise qnet.QnetError("resultCode 99: 공단 서버 연결 실패", "99")
        return (fix / f"qnet_trade_{j}.xml").read_text(encoding="utf-8")
    dicts, out, prev, prev_alias, calls = _info_setup(tmp_path, monkeypatch, respond)

    main(["qnet-info", "--dict", str(dicts), "--out", str(out)])

    info = json.loads((out / "qnet_info.json").read_text(encoding="utf-8"))
    assert set(info) == {"qnet-7796", "qnet-7798"} and info["qnet-7798"] == prev["qnet-7798"]
    aliases = json.loads((dicts / "certifications_qnet_aliases.json").read_text(encoding="utf-8"))
    assert prev_alias[0] in aliases
    failed = json.loads((out / "qnet_info_failed.json").read_text(encoding="utf-8"))
    assert [(f["cert_id"], f["kept_previous"]) for f in failed] == [("qnet-7798", True)]


def test_qnet_info_stops_on_key_or_limit_error_without_writing(tmp_path, monkeypatch):
    import pytest
    dicts, out, prev, prev_alias, calls = _info_setup(
        tmp_path, monkeypatch, lambda j, fix: (fix / "qnet_gateway_error.xml").read_text(encoding="utf-8"))
    before = (out / "qnet_info.json").read_text(encoding="utf-8")

    with pytest.raises(SystemExit, match="20"):
        main(["qnet-info", "--dict", str(dicts), "--out", str(out)])

    assert calls == ["7796"]                                       # 다음 종목도 똑같이 실패하므로 바로 멈춘다
    assert (out / "qnet_info.json").read_text(encoding="utf-8") == before


def test_qnet_info_clears_old_failure_report(tmp_path, monkeypatch):
    dicts, out, *_ = _info_setup(tmp_path, monkeypatch,
                                 lambda j, fix: (fix / f"qnet_trade_{j}.xml").read_text(encoding="utf-8"))
    (out / "qnet_info_failed.json").write_text("[]", encoding="utf-8")
    main(["qnet-info", "--dict", str(dicts), "--out", str(out)])
    assert not (out / "qnet_info_failed.json").exists()


def _curricula_setup(tmp_path, entries):
    import shutil
    from pathlib import Path
    raw = tmp_path / "raw"; (raw / "2026/regular").mkdir(parents=True)
    for i, _ in enumerate(entries, 1):
        shutil.copy(Path(__file__).parent / "fixtures/mjc/2026_regular_정보통신공학과.pdf",
                    raw / f"2026/regular/정보통신공학과_BF{i}.pdf")
    _write(raw / "manifest.json", [
        {"year": 2026, "program": "regular", "unit": u, "title": "t", "data_idx": f"BD{i}",
         "file": f"2026/regular/정보통신공학과_BF{i}.pdf", "sha256": str(i)} for i, u in enumerate(entries, 1)])
    units = tmp_path / "units.json"
    _write(units, {"regular": {"itc": ["정보통신공학과", "정보통신과"]}, "advanced": {}, "contract": {}})
    return raw, units, tmp_path / "cur"


def test_mjc_curricula_removes_outputs_no_longer_produced(tmp_path):
    raw, units, out = _curricula_setup(tmp_path, ["정보통신공학과"])
    (out / "2025/regular").mkdir(parents=True)
    _write(out / "2025/regular/mjc-old.json", {"courses": []})      # 이전 실행에서 만든, 지금은 원본이 없는 학과
    main(["mjc-curricula", "--raw", str(raw), "--units", str(units), "--out", str(out)])
    assert sorted(p.relative_to(out).as_posix() for p in out.glob("*/*/*.json")) == ["2026/regular/mjc-itc.json"]


def test_mjc_curricula_refuses_two_sources_for_one_output(tmp_path):
    import pytest
    raw, units, out = _curricula_setup(tmp_path, ["정보통신공학과", "정보통신과"])   # 같은 학과로 해석되는 두 PDF
    with pytest.raises(SystemExit, match="mjc-itc"):
        main(["mjc-curricula", "--raw", str(raw), "--units", str(units), "--out", str(out)])


def test_mjc_curricula_skips_excluded_departments(tmp_path):
    # 팀 결정(2026-10-19): 자유전공 3개는 서비스에서 뺀다. 원본 PDF가 있어도 변환하지 않고 이유를 보고한다
    raw, units, out = _curricula_setup(tmp_path, ["정보통신공학과"])
    u = json.loads(units.read_text(encoding="utf-8")); u["excluded"] = ["mjc-itc"]
    _write(units, u)
    (out / "2025/regular").mkdir(parents=True)
    _write(out / "2025/regular/mjc-itc.json", {"courses": []})          # 이전 실행의 산출물도 지워진다
    main(["mjc-curricula", "--raw", str(raw), "--units", str(units), "--out", str(out)])
    assert list(out.glob("*/*/*.json")) == []
    rep = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert rep["parsed"] == 0
    assert rep["skipped"] == [{"file": "2026/regular/정보통신공학과_BF1.pdf", "reason": "excluded: mjc-itc"}]


def test_mjc_curricula_skips_excluded_programs(tmp_path):
    # 계약학과는 서비스에서 프로그램째 뺀다(사용자 판단 2026-10-19) — units에 없는 새 계약학과도 같이 빠진다
    raw, units, out = _curricula_setup(tmp_path, ["정보통신공학과"])
    m = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    m.append({**m[0], "program": "contract", "unit": "새계약학과", "data_idx": "BD9"})
    _write(raw / "manifest.json", m)
    u = json.loads(units.read_text(encoding="utf-8")); u["excluded_programs"] = ["contract"]
    _write(units, u)
    main(["mjc-curricula", "--raw", str(raw), "--units", str(units), "--out", str(out)])
    assert [p.relative_to(out).as_posix() for p in out.glob("*/*/*.json")] == ["2026/regular/mjc-itc.json"]
    rep = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert rep["parsed"] == 1
    assert rep["skipped"] == [{"file": "2026/regular/정보통신공학과_BF1.pdf", "reason": "excluded program: contract"}]


def test_mjc_faculty_step_drops_pages_of_excluded_programs(tmp_path, monkeypatch):
    # 계약학과(F계열) 소개 페이지도 뺀다 — 원문 HTML은 남기고, 이전 실행의 변환 결과는 지우고, 리포트에 코드를 남긴다
    from pathlib import Path
    from pipeline.sources import mjc_faculty
    fix = Path(__file__).parent / "fixtures/mjc"
    pages = [{"code": c, "url": f"u/{c}", "html": "<html/>",
              **mjc_faculty.parse_faculty((fix / f"faculty_{c}.html").read_text(encoding="utf-8"))}
             for c in ("A08", "F02")]
    monkeypatch.setattr(mjc_faculty, "crawl", lambda: pages)
    cur = tmp_path / "cur" / "2026" / "advanced"; cur.mkdir(parents=True)
    _write(cur / "mjc-adv-itc.json", {"dept_id": "mjc-adv-itc"})
    units = tmp_path / "units.json"
    _write(units, {"regular": {"itc": ["정보통신공학과"]}, "advanced": {"itc": ["정보통신공학과"]},
                   "contract": {"ai-bigdata": ["AI·빅데이터학과"]}, "excluded_programs": ["contract"]})
    dicts = tmp_path / "dict"; dicts.mkdir()
    _write(dicts / "certifications.json", [])
    out, raw = tmp_path / "depts", tmp_path / "raw"
    out.mkdir()
    _write(out / "F02.json", {"code": "F02"})                 # 이전 실행의 산출물

    main(["mjc-faculty", "--out", str(out), "--raw", str(raw), "--curricula", str(tmp_path / "cur"),
          "--units", str(units), "--dict", str(dicts)])

    assert (out / "A08.json").exists() and not (out / "F02.json").exists()
    assert (raw / "F02.html").exists()
    rep = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert rep["pages"] == 1 and rep["excluded_pages"] == ["F02"]


def test_kdata_schedule_step(tmp_path):
    csv_path = tmp_path / "kdata.csv"
    csv_path.write_bytes(("순번,시험명,시험구분,회차,시험일,시험시작시간,접수시작일,접수마감일,시험장소,합격자발표일,시험유형\n"
                          "1,데이터분석 준전문가(ADsP),일반검정,51,2026-10-31,10:00:00,2026-09-28,2026-10-02,전국,2026-11-20,필기\n")
                         .encode("cp949"))
    out = tmp_path / "exam"

    main(["kdata-schedule", "--csv", str(csv_path), "--year", "2026", "--out", str(out)])

    by_cert = json.loads((out / "kdata_schedule_2026.json").read_text(encoding="utf-8"))
    assert [r["impl_seq"] for r in by_cert["kdata-adsp"]] == [51]


def test_toeic_schedule_step_keeps_saved_past_rounds(tmp_path):
    from pathlib import Path
    out = tmp_path / "exam"; out.mkdir()
    _write(out / "toeic_schedule.json", {"lang-toeic": [{"impl_seq": 580, "impl_year": 2026}]})

    main(["toeic-schedule", "--html", str(Path(__file__).parent / "fixtures/toeic_schedule.html"), "--out", str(out)])

    saved = json.loads((out / "toeic_schedule.json").read_text(encoding="utf-8"))
    assert [r["impl_seq"] for r in saved["lang-toeic"]] == [580, 581, 586]


def test_toeic_schedule_step_fetches_page_when_no_file_given(tmp_path, monkeypatch):
    from pathlib import Path
    from pipeline.sources import toeic
    page = (Path(__file__).parent / "fixtures/toeic_schedule.html").read_text(encoding="utf-8")
    seen = []
    monkeypatch.setattr(toeic, "fetch", lambda raw_dir, today: seen.append(raw_dir) or page)
    out = tmp_path / "exam"

    main(["toeic-schedule", "--out", str(out), "--raw", str(tmp_path / "raw")])

    assert seen == [tmp_path / "raw"]
    assert len(json.loads((out / "toeic_schedule.json").read_text(encoding="utf-8"))["lang-toeic"]) == 2


def test_dept_certs_advanced_uses_gisa_real_data():
    """C37 — 실제 데이터: 전공심화 학과 안내 자격에 산업기사가 남지 않는다(같은 사다리에 기사가 있으면).
    일반 학과는 그대로 — 정보통신공학과는 정보처리산업기사, 전공심화 정보통신공학과는 정보처리기사."""
    from pathlib import Path
    from pipeline.ladders import build_ladders, certs_from_entries
    from pipeline.run import load_cert_dict, load_dept_certs
    data = Path(__file__).resolve().parent.parent / "data"
    dc = load_dept_certs(data / "dict", data / "depts/mjc")
    assert "qnet-2290" in dc["mjc-itc"] and "qnet-1320" not in dc["mjc-itc"]
    assert "qnet-1320" in dc["mjc-adv-itc"] and "qnet-2290" not in dc["mjc-adv-itc"]
    certs = certs_from_entries(load_cert_dict(data / "dict"))
    ladders, grade = build_ladders(certs), {c["cert_id"]: c["grade"] for c in certs}
    has_gisa = {k for cid, k in ladders.items() if grade[cid] == "기사"}
    left = [(d, c) for d, cs in dc.items() if d.startswith("mjc-adv-") for c in cs
            if grade.get(c) == "산업기사" and ladders.get(c) in has_gisa]
    assert left == []


def test_mjc_curricula_applies_fixes_and_reports_unused(tmp_path):
    raw, units, out = _curricula_setup(tmp_path, ["정보통신공학과"])
    fixes = tmp_path / "fixes.json"
    _write(fixes, {"fixes": [
        {"dept_id": "mjc-itc", "entry_year": 2026, "year": 1, "semester": 1, "name": "인터넷프로그래밍",
         "set": {"credits": 9}, "_evidence": "e"},
        {"dept_id": "mjc-none", "entry_year": 2026, "year": 1, "semester": 1, "name": "x",
         "set": {"credits": 1}, "_evidence": "e"}]})
    main(["mjc-curricula", "--raw", str(raw), "--units", str(units), "--out", str(out), "--fixes", str(fixes)])
    cur = json.loads((out / "2026/regular/mjc-itc.json").read_text(encoding="utf-8"))
    assert next(c for c in cur["courses"] if c["name"] == "인터넷프로그래밍")["credits"] == 9
    rep = json.loads((out / "_report.json").read_text(encoding="utf-8"))
    assert rep["fixes"] == {"applied": 1, "unused": ["mjc-none 2026 x"]}     # 만들지 않은 교육과정의 것은 보고만
