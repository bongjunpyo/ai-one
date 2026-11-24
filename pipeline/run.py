"""파이프라인 실행 진입점. 단계는 서로 독립이고 다시 실행해도 같은 결과(멱등).

    uv run python -m pipeline.run mjc-board --year-from 2024 --year-to 2026
    uv run python -m pipeline.run mjc-curricula
    uv run python -m pipeline.run mjc-liberal-board   # 교양 교육과정표 PDF + 교과목 소개 원본
    uv run python -m pipeline.run mjc-liberal         # → data/liberal/mjc.json
    uv run python -m pipeline.run mjc-faculty
    uv run python -m pipeline.run qnet-list
    uv run python -m pipeline.run qnet-info
    uv run python -m pipeline.run qnet-schedule --year 2027
    uv run python -m pipeline.run kdata-schedule --csv data/raw/kdata/<받은 파일>.csv --year 2026
    uv run python -m pipeline.run toeic-schedule
    uv run python -m pipeline.run ncs      # data/raw/ncs/의 CSV 두 개(사람이 받음) → 교차 확인 근거
"""

import argparse
import json
import time
from pathlib import Path

from pipeline.certs import build_index, resolve_many
from pipeline.links import build_links, drop_overbroad, link_report
from pipeline.env import load_env
from pipeline.ladders import build_ladders, certs_from_entries, gisa_for_advanced
from pipeline.profiles import cert_report, is_advanced, is_excluded_page, link_profiles, referenced_certs
from pipeline import liberal
from pipeline.sources import kdata, mjc_board, mjc_faculty, mjc_liberal, mjc_notices, qnet, toeic
from pipeline.sources.mjc_curricula import build_curriculum, dept_id_for

ROOT = Path(__file__).resolve().parent.parent
PAGE = 50  # 시험일정 API numOfRows 상한(제3자 자료 기준, 실측 전)


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_cert_dict(dict_dir: Path) -> list[dict]:
    # certifications.json(수동: 어학·대한상의 등) + certifications_qnet.json(Q-Net 수집분)
    return [e for f in sorted(dict_dir.glob("certifications*.json"))
            for e in json.loads(f.read_text(encoding="utf-8"))]


def step_mjc_faculty(a) -> None:
    out, raw = Path(a.out), Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    units = json.loads(Path(a.units).read_text(encoding="utf-8"))
    profiles, excluded = [], []
    for page in (mjc_faculty.load_raw(raw) if a.from_raw else mjc_faculty.crawl()):
        (raw / f"{page['code']}.html").write_text(page.pop("html"), encoding="utf-8")
        if is_excluded_page(page, units):      # 서비스에서 뺀 프로그램(계약학과)의 페이지 — 원문은 남기고 변환 결과는 지운다
            (out / f"{page['code']}.json").unlink(missing_ok=True)
            excluded.append(page["code"])
            continue
        _dump(out / f"{page['code']}.json", page)
        profiles.append(page)
    dept_ids = sorted({f.stem for f in Path(a.curricula).glob("*/*/*.json") if not f.stem.startswith("_")})
    links = link_profiles(dept_ids, profiles, units)
    _dump(out / "_links.json", links)
    report = {"pages": len(profiles), "excluded_pages": sorted(excluded),
              "missing_sections": {p["code"]: p["missing_sections"] for p in profiles if p["missing_sections"]},
              "unlinked_depts": [d for d, c in links.items() if c is None],
              "certificates": cert_report(profiles, build_index(load_cert_dict(Path(a.dict))))}
    _dump(out / "_report.json", report)
    c = report["certificates"]
    print(f"학과 페이지 {len(profiles)} · 교육과정 학과 {len(links)}개 중 연결 {len(links) - len(report['unlinked_depts'])} · "
          f"자격 문자열 {c['unique_strings']}종 중 해석 {c['resolved']}")

def step_qnet_list(a) -> None:
    text = qnet.fetch(qnet.LIST_URL, {}, ROOT / "data/raw/qnet", "qual_list")
    certs = qnet.parse_qual_list(text)
    _dump(Path(a.dict) / "certifications_qnet.json", certs)
    print(f"Q-Net 종목 {len(certs)}개 저장")


def step_qnet_info(a) -> None:
    certs = json.loads((Path(a.dict) / "certifications_qnet.json").read_text(encoding="utf-8"))
    info_f, alias_f = Path(a.out) / "qnet_info.json", Path(a.dict) / "certifications_qnet_aliases.json"
    failed_f = Path(a.out) / "qnet_info_failed.json"
    prev = json.loads(info_f.read_text(encoding="utf-8")) if info_f.exists() else {}
    prev_alias = {x["cert_id"]: x for x in json.loads(alias_f.read_text(encoding="utf-8"))} if alias_f.exists() else {}
    info, aliases, failed = {}, [], []
    for c in certs:
        if c["source"] != "qnet_tech":
            continue
        cid = c["cert_id"]
        try:
            t = qnet.parse_trade_info(qnet.fetch(qnet.INFO_URL, {"jmCd": c["qnet_jmcd"]},
                                                 ROOT / "data/raw/qnet/info", f"info_{c['qnet_jmcd']}",
                                                 use_cache=a.use_cache))
        except qnet.QnetError as e:
            if e.fatal:     # 키·한도 문제 — 아무것도 쓰지 않고 멈춘다(이전 산출물 그대로, 받은 원문은 캐시로 남음)
                raise
            # 이 종목만 실패: 이전 값을 남긴다. 지우면 다음 적재에서 시험과목·연결이 사라진다
            failed.append({"cert_id": cid, "error": str(e), "kept_previous": cid in prev})
            if cid in prev:
                info[cid] = prev[cid]
                aliases += [prev_alias[cid]] if cid in prev_alias else []
            continue
        finally:
            time.sleep(qnet.INFO_DELAY)
        info[cid] = {k: t[k] for k in ("name", "related_depts", "subjects", "old_names")}
        if t["old_names"]:
            aliases.append({"cert_id": cid, "aliases": t["old_names"], "basis": "qnet_info_text"})
    _dump(info_f, info)
    _dump(alias_f, aliases)
    if failed:
        _dump(failed_f, failed)
    else:
        failed_f.unlink(missing_ok=True)
    n = sum(1 for v in info.values() if v["subjects"]["written"] or v["subjects"]["practical"])
    print(f"종목 {len(info)}개 · 시험과목 추출 {n} · 옛 이름 발견 {len(aliases)} · 실패 {len(failed)}")


def step_qnet_schedule(a) -> None:
    rounds, page = [], 1
    while True:
        params = {"numOfRows": PAGE, "pageNo": page, "dataFormat": "xml", "implYy": a.year, "qualgbCd": a.qualgb}
        batch = qnet.parse_schedule(
            qnet.fetch(qnet.SCHEDULE_URL, params, ROOT / "data/raw/qnet", f"schedule_{a.year}_{a.qualgb}_p{page}"))
        rounds += batch
        if len(batch) < PAGE:
            break
        page += 1
    _dump(ROOT / f"data/exam/qnet_schedule_{a.year}_{a.qualgb}.json", rounds)
    print(f"{a.year}년 {a.qualgb} 회차 {len(rounds)}개 저장")


def step_kdata_schedule(a) -> None:
    """데이터자격검정 시험일정 파일(공공데이터포털, 사람이 받음) → data/exam/kdata_schedule_{연도}.json"""
    by_cert = kdata.parse_schedule(kdata.read_csv(Path(a.csv)), a.year)
    _dump(Path(a.out) / f"kdata_schedule_{a.year}.json", by_cert)
    print(f"{a.year}년 데이터자격검정 {len(by_cert)}종 · 회차 {sum(map(len, by_cert.values()))}개 저장")


def step_toeic_schedule(a) -> None:
    """토익 시험일정 페이지 → data/exam/toeic_schedule.json. 페이지는 앞으로의 회차만 보여 줘 저장본에 쌓는다."""
    from datetime import date
    page = Path(a.html).read_text(encoding="utf-8") if a.html else toeic.fetch(Path(a.raw), date.today())
    new = toeic.parse_schedule(page)
    path = Path(a.out) / "toeic_schedule.json"
    old = json.loads(path.read_text(encoding="utf-8"))[toeic.CERT_ID] if path.exists() else []
    rounds = toeic.merge_rounds(old, new)
    _dump(path, {toeic.CERT_ID: rounds})
    print(f"토익 회차 {len(rounds)}개 저장 (페이지 {len(new)} · 저장본에만 있는 지난 회차 {len(rounds) - len(new)})")


def step_mjc_board(a) -> None:
    years = set(range(a.year_from, a.year_to + 1))
    m = mjc_board.crawl(Path(a.out), years, set(a.programs))
    print(f"첨부 {len(m)}개 저장 → {a.out}/manifest.json")


def step_mjc_curricula(a) -> None:
    raw, out = Path(a.raw), Path(a.out)
    units = json.loads(Path(a.units).read_text(encoding="utf-8"))
    fixes = json.loads(Path(a.fixes).read_text(encoding="utf-8"))["fixes"]   # 원본 표의 오기 바로잡기(사람 확인)
    files, skipped, written, fixed = [], [], {}, set()
    excluded = set(units.get("excluded", []))      # 서비스에서 뺀 학과(dept_id) — 원본이 있어도 변환하지 않는다
    excluded_programs = set(units.get("excluded_programs", []))   # 프로그램째 뺀다(계약학과) — 새 학과가 생겨도 같이 빠진다
    for e in json.loads((raw / "manifest.json").read_text(encoding="utf-8")):
        if not e["file"].lower().endswith(".pdf"):
            skipped.append({"file": e["file"], "reason": "not pdf"})
            continue
        if e["program"] in excluded_programs:
            skipped.append({"file": e["file"], "reason": f"excluded program: {e['program']}"})
            continue
        dept_id, _ = dept_id_for("mjc", e["program"], e["unit"], units)
        if dept_id in excluded:
            skipped.append({"file": e["file"], "reason": f"excluded: {dept_id}"})
            continue
        cur, issues = build_curriculum("mjc", e, raw / e["file"], units, fixes)
        if cur.get("fixes"):      # 그 교육과정의 것은 전부 적용됐거나 build_curriculum이 멈췄다
            fixed |= {i for i, f in enumerate(fixes) if (f["dept_id"], f["entry_year"]) == (cur["dept_id"], e["year"])}
        if not cur["courses"]:
            skipped.append({"file": e["file"], "reason": "; ".join(issues)})
            continue
        target = out / str(e["year"]) / e["program"] / f"{cur['dept_id']}.json"
        if target in written:   # 두 교과과정표가 한 파일로 — 뒤 것이 앞 것을 조용히 덮지 않게
            raise SystemExit(f"{written[target]} · {e['file']} 둘 다 {e['year']}/{e['program']}/{cur['dept_id']}로 "
                             f"변환됩니다 — mjc_units.json 확인")
        written[target] = e["file"]
        _dump(target, cur)
        files.append({"file": e["file"], "dept_id": cur["dept_id"], "entry_year": e["year"],
                      "program": e["program"], "courses": len(cur["courses"]),
                      "credits": sum(c["credits"] or 0 for c in cur["courses"]), "issues": issues})
    for f in out.glob("*/*/*.json"):   # 원본 목록에 없는 학과 파일(학과명 변경·삭제)은 지운다 — 출력 = 원본 목록
        if f not in written and not f.name.startswith("_"):
            f.unlink()
    unused = [f"{f['dept_id']} {f['entry_year']} {f['name']}" for i, f in enumerate(fixes) if i not in fixed]
    _dump(out / "_report.json", {"parsed": len(files), "skipped": skipped,
                                 "fixes": {"applied": len(fixed), "unused": unused}, "files": files})
    print(f"교육과정 {len(files)}개 변환 · 건너뜀 {len(skipped)} · "
          f"이슈 있는 파일 {sum(1 for f in files if f['issues'])}")


def step_mjc_liberal_board(a) -> None:
    m = mjc_liberal.crawl(Path(a.out))
    print(f"교양표 {len(m['posts'])}개 · 교과목 소개 저장 → {a.out}/manifest.json")


def step_mjc_notices(a) -> None:
    """공지사항 · 학사공지(최근 --days일) + 학사일정 → data/notices/mjc/ (DATA-02). 시연 전에 사람이 한 번 돌린다."""
    from datetime import date, timedelta
    today = date.today()
    since = date.fromisoformat(a.since) if a.since else today - timedelta(days=a.days)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    notices = mjc_notices.collect(mjc_notices.BOARDS, since, Path(a.raw))
    schedule = mjc_notices.collect_schedule([(y, h) for y in a.years or [today.year] for h in (1, 2)])
    stamp = {"fetched_at": today.isoformat(), "since": since.isoformat()}
    (out / "notices.json").write_text(json.dumps({**stamp, "notices": notices}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "schedule.json").write_text(json.dumps({**stamp, "schedule": schedule}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    rep = {**stamp, **mjc_notices.report(notices, schedule)}
    (out / "_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(" · ".join(f"{k} {v}" for k, v in rep.items()))


def step_mjc_liberal(a) -> None:
    """교양표 PDF(학년도마다, 같은 해의 변경 안내는 뒤) + 교과목 소개 → data/liberal/mjc.json + _report_mjc.json"""
    raw, out = Path(a.raw), Path(a.out)
    m = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    units = json.loads(Path(a.units).read_text(encoding="utf-8"))
    aliases = json.loads(Path(a.aliases).read_text(encoding="utf-8"))
    limits = json.loads(Path(a.limits).read_text(encoding="utf-8"))
    posts = sorted(m["posts"], key=lambda p: (p["year"], p["data_idx"]))
    parsed, files = [], {}
    for p in posts:
        courses, issues = liberal.parse_pdf(raw / p["file"], p["year"])
        parsed.append((p["year"], courses))
        files[p["file"]] = {"year": p["year"], "rows": len(courses), "issues": issues}
    intro = liberal.parse_intro((raw / m["intro"]["file"]).read_text(encoding="utf-8"))
    extra = json.loads(Path(a.timetable).read_text(encoding="utf-8"))
    data, rep = liberal.build("mjc", parsed, intro, units, aliases, limits, extra)
    sources = {"posts": [{k: p.get(k) for k in ("year", "title", "data_idx", "attach_idx", "filename", "file", "sha256")}
                         for p in posts],
               "intro": {k: m["intro"].get(k) for k in ("url", "file", "sha256")}}
    _dump(out / "mjc.json", {"school_id": data["school_id"], "sources": sources, "years": data["years"]})
    _dump(out / "_report_mjc.json", {"files": files, "intro_courses": len(intro), **rep})
    print(f"교양 {' · '.join(f'{y}년 {sum(v.values())}' for y, v in rep['years'].items())} · "
          f"학과 못 찾음 {len(rep['unmatched_depts'])} · 이슈 {sum(len(f['issues']) for f in files.values())}")


def schedule_targets(qnet_certs: list[dict], referenced: list[str], scope: dict) -> list[str]:
    """일정을 받을 Q-Net 종목 = 학과 안내 종목 + 범위 파일의 등급 전 종목 + 지정 종목 (DATA-04).
    종목코드 없는 항목은 조회할 수 없어 뺀다. 범위 파일의 cert_id가 사전에 없으면 멈춘다(오타를 조용히 넘기지 않게)."""
    known = {c["cert_id"]: c for c in qnet_certs}
    unknown = sorted(set(scope.get("cert_ids", {})) - set(known))
    if unknown:
        raise SystemExit(f"qnet_schedule_scope.json: 사전에 없는 종목 {unknown}")
    grades = set(scope.get("grades", {}))
    ids = set(referenced) | set(scope.get("cert_ids", {})) | {c["cert_id"] for c in qnet_certs if c.get("grade") in grades}
    return sorted(i for i in ids if known.get(i, {}).get("qnet_jmcd"))


def step_qnet_schedule_certs(a) -> None:
    """학과 페이지가 안내하는 Q-Net 종목 + 범위 파일(data/dict/qnet_schedule_scope.json)의 종목을 종목코드로 일정 조회
    (기능사는 종목마다 회차가 다르다. 기사는 전 종목 — 전공심화 학사학위로 바로 응시, DATA-04)."""
    index = build_index(load_cert_dict(Path(a.dict)))
    profiles = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(Path(a.depts).glob("[A-Z]*.json"))]
    qnet_certs = json.loads((Path(a.dict) / "certifications_qnet.json").read_text(encoding="utf-8"))
    scope_file = Path(a.dict) / "qnet_schedule_scope.json"
    scope = json.loads(scope_file.read_text(encoding="utf-8")) if scope_file.exists() else {}
    jmcd = {c["cert_id"]: c.get("qnet_jmcd") for c in qnet_certs}
    by_cert = {}
    for cid in schedule_targets(qnet_certs, referenced_certs(profiles, index, prefix="qnet-"), scope):
        params = {"numOfRows": PAGE, "pageNo": 1, "dataFormat": "xml", "implYy": a.year, "jmCd": jmcd[cid]}
        by_cert[cid] = qnet.parse_schedule(
            qnet.fetch(qnet.SCHEDULE_URL, params, ROOT / "data/raw/qnet/schedule", f"schedule_{a.year}_{jmcd[cid]}",
                       use_cache=a.use_cache))
        time.sleep(qnet.INFO_DELAY)
    _dump(Path(a.out) / f"qnet_schedule_{a.year}_by_cert.json", by_cert)
    print(f"{a.year}년 종목 {len(by_cert)}개 · 회차 {sum(map(len, by_cert.values()))}건 · "
          f"일정 없음 {sum(1 for v in by_cert.values() if not v)}")


def load_dept_certs(dict_dir: Path, depts_dir: Path) -> dict[str, set[str]]:
    """교육과정 학과 → 그 학과 소개 페이지가 안내하는 자격 cert_id 집합 (links·review 공용).
    전공심화 학과는 일반 학과 페이지를 쓰므로 산업기사를 같은 사다리의 기사로 바꾼다(C37)."""
    entries = load_cert_dict(dict_dir)
    index = build_index(entries)
    certs = certs_from_entries(entries)
    ladders = build_ladders(certs)
    links_map = json.loads((depts_dir / "_links.json").read_text(encoding="utf-8"))
    profiles = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in depts_dir.glob("[A-Z][0-9][0-9].json")}
    out = {d: {cid for s in profiles[code].get("certificates", []) for cid in resolve_many(s, index)}
           for d, code in links_map.items() if code in profiles}
    return {d: gisa_for_advanced(v, ladders, certs) if is_advanced(d) else v for d, v in out.items()}


def link_inputs(a) -> dict:
    """links·embed 공용 입력: 과목(학과별), 학과 안내 자격, 시험과목(+출제기준 용어), 출제기준 현재 버전, 수동 사전."""
    desc_file = Path(a.descriptions) / "mjc_moe.json"
    descs = json.loads(desc_file.read_text(encoding="utf-8"))["courses"] if desc_file.exists() else {}
    courses: dict[str, dict] = {}
    for f in sorted(Path(a.curricula).glob("*/*/*.json")):
        cur = json.loads(f.read_text(encoding="utf-8"))
        for co in cur["courses"]:
            courses.setdefault(cur["dept_id"], {})[co["course_id"]] = {
                "course_id": co["course_id"], "name": co["name"], "talent_type": co.get("talent_type"),
                "description": (descs.get(co["course_id"]) or {}).get("description")}
    dept_certs = load_dept_certs(Path(a.dict), Path(a.depts))
    from pipeline import subjects as exam
    allsub, manual_subj = exam.load(Path(a.exam))
    subjects = {cid: [{"phase": ph, "ord": i, "name": n} for ph in ("written", "practical")
                      for i, n in enumerate(v[ph], 1)] for cid, v in allsub.items()}
    for (cid, ph, i), terms in exam.manual_terms(manual_subj).items():   # Q-Net 밖 자격: 공식 출제항목을 용어로
        for s in subjects[cid]:
            if (s["phase"], s["ord"]) == (ph, i):
                s.update(terms=terms, combined=False)
    criteria: dict[str, dict] = {}
    unmatched: dict[str, list] = {}
    from datetime import date
    today = a.today or date.today().isoformat()      # 출제기준 버전 선택 기준일 → 리포트에 남긴다 (날짜가 바뀌면 결과도 바뀜)
    crit_file = Path(a.exam) / "qnet_criteria.json"
    if crit_file.exists():
        from pipeline.sources.criteria import attach_terms, current_version, unmatched_groups
        for cid, versions in json.loads(crit_file.read_text(encoding="utf-8")).items():
            if cid in subjects and (v := current_version(versions, today)):
                subjects[cid] = attach_terms(subjects[cid], v)
                criteria[cid] = v
                if miss := unmatched_groups(subjects[cid], v):
                    unmatched[cid] = miss
    kw = Path(a.dict) / "subject_keywords.json"
    manual = json.loads(kw.read_text(encoding="utf-8")) if kw.exists() else {}
    manual = {k: v for k, v in manual.items() if not k.startswith("_")}
    return {"courses": courses, "dept_certs": dept_certs, "subjects": subjects, "criteria": criteria, "manual": manual,
            "criteria_today": today, "criteria_unmatched": unmatched}


def step_links(a) -> None:
    """과목 ↔ 시험과목 연결. 학과가 안내하는 자격증의 시험과목만, 그 학과(모든 입학년도) 과목과 맞춘다."""
    inp = link_inputs(a)
    courses, dept_certs, subjects, manual = inp["courses"], inp["dept_certs"], inp["subjects"], inp["manual"]
    links = build_links({d: sorted(v.values(), key=lambda x: x["course_id"]) for d, v in courses.items()},
                        dept_certs, subjects, manual)
    links, dropped = drop_overbroad(links)
    ncs_file, ncs = Path(a.exam) / "ncs_cert_units.json", {}
    if ncs_file.exists():
        from pipeline.sources.ncs import annotate_links, ncs_report
        talent = json.loads((Path(a.dict) / "talent_ncs.json").read_text(encoding="utf-8"))
        flat = {cid: c for v in courses.values() for cid, c in v.items()}
        links = annotate_links(links, flat, json.loads(ncs_file.read_text(encoding="utf-8"))["certs"], talent)
        ncs = ncs_report(links)
    _dump(Path(a.out) / "mjc_course_subject_links.json", links)
    report = {**link_report(links, dept_certs, subjects), "dropped_overbroad": dropped, "ncs": ncs,
              "criteria_today": inp["criteria_today"],
              "criteria_versions": {cid: {"file": v.get("file"), "period": v.get("period")}
                                    for cid, v in sorted(inp["criteria"].items())},
              "criteria_unmatched_groups": inp["criteria_unmatched"]}
    _dump(Path(a.out) / "_report.json", report)
    print(f"연결 {report['links']}건 (핵심 {report['core_links']}) · 학과×자격증 {report['pairs']}쌍 중 연결 있음 "
          f"{report['pairs_with_any_link']} · 너무 넓어 뺀 시험과목 {len(dropped)}")
    if ncs:
        print(f"NCS 대상 {ncs['ncs_target']} · 능력단위 일치 {ncs['unit_match']} (설명만 {ncs['unit_match_description']}) · "
              f"세분류 일치 {ncs['subclass_agree']} · 불일치 {ncs['subclass_disagree']} · 유형 사전 없음 "
              f"{ncs['ncs_target'] - ncs['talent_mapped']}")


def step_ncs(a) -> None:
    """NCS 능력단위↔자격종목(15157045) + 분류(15153998) CSV → data/exam/ncs_cert_units.json {cert_id: [능력단위…]}"""
    from pipeline.sources.ncs import build_cert_units, read_classes, read_csv
    raw = Path(a.raw)
    def newest(pattern: str) -> Path:     # 파일명 끝 날짜(_YYYYMMDD)가 가장 늦은 것. 없으면 무엇을 받아야 하는지 알린다
        found = sorted(raw.glob(pattern))
        if not found:
            raise SystemExit(f"{raw}에 {pattern} 파일이 없습니다 (data.go.kr 15157045·15153998 CSV)")
        return found[-1]
    units_csv = newest("*NCS능력단위별_자격종목조회*.csv")
    class_csv = newest("*NCS*분류*.csv")
    index = build_index(load_cert_dict(Path(a.dict)))
    units, rep = build_cert_units(read_csv(units_csv), read_classes(class_csv), lambda n: resolve_many(n, index))
    _dump(Path(a.out) / "ncs_cert_units.json", {"source": {"units": "data.go.kr 15157045 " + units_csv.name,
                                                           "classes": "data.go.kr 15153998 " + class_csv.name},
                                                "certs": units})
    _dump(Path(a.out) / "_report_ncs.json", rep)
    print(f"NCS 자격 {rep['certs']} · 능력단위 {rep['units']} · 자격 이름 못 찾음 {len(rep['unresolved_certs'])}")


def step_qnet_eligibility(a) -> None:
    """Q-Net 응시자격별 안내(사람이 브라우저에 표시된 본문을 등급별로 저장) → data/exam/qnet_eligibility.json"""
    import datetime
    import hashlib

    from pipeline.sources.eligibility import SUMMARY, parse_grade, read_capture
    out_f = Path(a.out) / "qnet_eligibility.json"
    grades, order = {}, []
    for f in sorted(Path(a.raw).glob("elig_*.json")):
        cap = read_capture(f)
        if not cap.get("text", "").strip():
            raise SystemExit(f"{f.name}: {cap.get('grade')} 본문이 비어 있습니다 — 화면이 다 채워진 뒤 다시 저장하세요")
        g = {"grade": cap["grade"], "text": cap["text"]} if cap["grade"] == "서비스분야" else parse_grade(cap["text"])   # 서비스분야는 종목별 표
        g["summary"] = SUMMARY.get(g["grade"])
        g["source"] = {"url": cap["url"], "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
        grades[g["grade"]] = g
        order.append(int(f.stem.split("_")[1]))
    if not grades:
        raise SystemExit(f"{a.raw}에 elig_*.json이 없습니다 (Q-Net 응시자격별 안내를 등급별로 저장)")
    prev = json.loads(out_f.read_text(encoding="utf-8")) if out_f.exists() else {}
    same = {k: v["source"]["sha256"] for k, v in prev.get("grades", {}).items()} == {k: v["source"]["sha256"] for k, v in grades.items()}
    checked = prev["checked_at"] if same and prev.get("checked_at") else datetime.date.today().isoformat()
    _dump(out_f, {"source": "Q-Net 응시자격별 안내 (https://www.q-net.or.kr/crf006.do?id=crf00603)", "checked_at": checked,
                  "note": "paths·definitions 문구는 원문 그대로(기준). summary는 서비스가 쓴 요약. 서비스분야는 종목별 표라 본문(text)만 둔다.", "grades": grades})
    print(f"응시자격 {len(grades)}개 등급 · 확인일 {checked}")


def step_moe_descriptions(a) -> None:
    """교육부 교육과정 XLSX(사람이 내려받음) → 명지 과목 설명 data/descriptions/mjc_moe.json"""
    from openpyxl import load_workbook

    from pipeline.sources.moe import match_moe
    ws = load_workbook(a.xlsx, read_only=True).worksheets[0]
    it = ws.iter_rows(values_only=True)
    header = next(r for r in it if r and r[0] == "조사년도")      # 위쪽 안내문 행 건너뜀
    rows = [dict(zip(header, r)) for r in it]
    courses: dict[str, set] = {}
    for f in Path(a.curricula).glob("*/*/*.json"):
        cur = json.loads(f.read_text(encoding="utf-8"))
        courses.setdefault(cur["dept_id"], set()).update(c["course_id"] for c in cur["courses"])
    out, rep = match_moe(rows, json.loads(Path(a.units).read_text(encoding="utf-8")), courses)
    _dump(Path(a.out) / "mjc_moe.json", {"source": {"dataset": "data.go.kr 15152063", "file": Path(a.xlsx).name},
                                         "courses": out})
    _dump(Path(a.out) / "_report_moe.json", rep)
    print(f"명지 행 {rep['rows']} · 설명 붙음 {rep['matched']} · 설명 없음 {rep['no_description']} · "
          f"과목 못 찾음 {rep['course_not_found']} · 학과 못 찾음 {rep['unit_not_found']}")


def step_qnet_criteria(a) -> None:
    """Q-Net 출제기준 PDF(뷰어에서 저장) → data/exam/qnet_criteria.json {cert_id: [버전…]}"""
    from pipeline.sources.criteria import parse_criteria
    names = {c["name"]: c["cert_id"] for c in json.loads(
        (Path(a.dict) / "certifications_qnet.json").read_text(encoding="utf-8"))}
    out: dict[str, list] = {}
    unknown = []
    for f in sorted(Path(a.raw).glob("*.pdf")):
        c = parse_criteria(f)
        cid = names.get(c.get("name"))
        if not cid:
            unknown.append(f.name)
            continue
        out.setdefault(cid, []).append({"period": c["period"], "file": f.name,
                                        "written": c["written"], "practical": c["practical"]})
    _dump(Path(a.out) / "qnet_criteria.json", out)
    n = sum(len(g["items"]) for vs in out.values() for v in vs for ph in ("written", "practical") for g in v[ph])
    print(f"출제기준 {sum(map(len, out.values()))}개 버전 · 자격 {len(out)} · 항목 {n} · 이름 못 찾음 {unknown}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="pipeline.run")
    sub = p.add_subparsers(dest="step", required=True)
    f = sub.add_parser("mjc-faculty", help="명지 학과 소개 페이지 → data/depts/mjc/{코드}.json + _links.json")
    f.add_argument("--out", default=str(ROOT / "data/depts/mjc"))
    f.add_argument("--raw", default=str(ROOT / "data/raw/mjc/faculty"))
    f.add_argument("--curricula", default=str(ROOT / "data/curricula/mjc"))
    f.add_argument("--units", default=str(ROOT / "data/schools/mjc_units.json"))
    f.add_argument("--dict", default=str(ROOT / "data/dict"))
    f.add_argument("--from-raw", action="store_true", help="저장된 원문 HTML로 재파싱(재수집 안 함)")
    q = sub.add_parser("qnet-list", help="Q-Net 국가자격 종목 목록 → data/dict/certifications_qnet.json")
    q.add_argument("--dict", default=str(ROOT / "data/dict"))
    i = sub.add_parser("qnet-info", help="Q-Net 종목별 자격정보 → data/exam/qnet_info.json + 옛 이름 별칭")
    i.add_argument("--dict", default=str(ROOT / "data/dict"))
    i.add_argument("--out", default=str(ROOT / "data/exam"))
    i.add_argument("--use-cache", action="store_true", help="이전에 받은 정상 원문 재사용(한도 절약)")
    sc = sub.add_parser("qnet-schedule-certs", help="학과 안내 + 범위 파일(qnet_schedule_scope.json) Q-Net 종목별 시험일정 → data/exam/qnet_schedule_{연도}_by_cert.json")
    sc.add_argument("--year", type=int, required=True)
    sc.add_argument("--dict", default=str(ROOT / "data/dict"))
    sc.add_argument("--depts", default=str(ROOT / "data/depts/mjc"))
    sc.add_argument("--out", default=str(ROOT / "data/exam"))
    sc.add_argument("--use-cache", action="store_true", help="이전에 받은 정상 원문 재사용(한도 절약)")
    lk = sub.add_parser("links", help="과목 ↔ 시험과목 연결 → data/links/mjc_course_subject_links.json")
    lk.add_argument("--curricula", default=str(ROOT / "data/curricula/mjc"))
    lk.add_argument("--depts", default=str(ROOT / "data/depts/mjc"))
    lk.add_argument("--dict", default=str(ROOT / "data/dict"))
    lk.add_argument("--exam", default=str(ROOT / "data/exam"))
    lk.add_argument("--out", default=str(ROOT / "data/links"))
    lk.add_argument("--descriptions", default=str(ROOT / "data/descriptions"))
    lk.add_argument("--today", help="출제기준 버전 선택 기준일 (기본: 오늘)")
    mo = sub.add_parser("moe-descriptions", help="교육부 교육과정 XLSX → 과목 설명 data/descriptions/")
    mo.add_argument("--xlsx", required=True)
    mo.add_argument("--curricula", default=str(ROOT / "data/curricula/mjc"))
    mo.add_argument("--units", default=str(ROOT / "data/schools/mjc_units.json"))
    mo.add_argument("--out", default=str(ROOT / "data/descriptions"))
    cr = sub.add_parser("qnet-criteria", help="출제기준 PDF → data/exam/qnet_criteria.json")
    cr.add_argument("--raw", default=str(ROOT / "data/raw/qnet/criteria"))
    cr.add_argument("--dict", default=str(ROOT / "data/dict"))
    cr.add_argument("--out", default=str(ROOT / "data/exam"))
    el = sub.add_parser("qnet-eligibility", help="Q-Net 응시자격별 안내 캡처 → data/exam/qnet_eligibility.json")
    el.add_argument("--raw", default=str(ROOT / "data/raw/qnet/eligibility"))
    el.add_argument("--out", default=str(ROOT / "data/exam"))
    n = sub.add_parser("ncs", help="NCS 능력단위↔자격종목 CSV → data/exam/ncs_cert_units.json")
    n.add_argument("--raw", default=str(ROOT / "data/raw/ncs"))
    n.add_argument("--dict", default=str(ROOT / "data/dict"))
    n.add_argument("--out", default=str(ROOT / "data/exam"))
    s = sub.add_parser("qnet-schedule", help="Q-Net 시험일정 → data/exam/")
    s.add_argument("--year", type=int, required=True)
    s.add_argument("--qualgb", default="T", choices=["T", "C", "W", "S"])
    kd = sub.add_parser("kdata-schedule", help="데이터자격검정 시험일정 CSV(공공데이터포털 15062838) → data/exam/kdata_schedule_{연도}.json")
    kd.add_argument("--csv", required=True)
    kd.add_argument("--year", type=int, required=True)
    kd.add_argument("--out", default=str(ROOT / "data/exam"))
    te = sub.add_parser("toeic-schedule", help="토익 시험일정 페이지 → data/exam/toeic_schedule.json (지난 회차 유지)")
    te.add_argument("--html", help="저장해 둔 페이지로 다시 변환(받지 않음)")
    te.add_argument("--raw", default=str(ROOT / "data/raw/toeic"))
    te.add_argument("--out", default=str(ROOT / "data/exam"))
    b = sub.add_parser("mjc-board", help="명지 교육과정 게시판 → 교과과정표 원본 + manifest")
    b.add_argument("--year-from", type=int, default=2024)
    b.add_argument("--year-to", type=int, default=2026)
    b.add_argument("--programs", nargs="+", default=["regular", "advanced", "contract"])
    b.add_argument("--out", default=str(ROOT / "data/raw/mjc/curricula"))
    c = sub.add_parser("mjc-curricula", help="교과과정표 PDF → data/curricula/mjc/{입학년도}/{과정}/")
    c.add_argument("--raw", default=str(ROOT / "data/raw/mjc/curricula"))
    c.add_argument("--units", default=str(ROOT / "data/schools/mjc_units.json"))
    c.add_argument("--fixes", default=str(ROOT / "data/dict/mjc_curriculum_fixes.json"))
    c.add_argument("--out", default=str(ROOT / "data/curricula/mjc"))
    lb = sub.add_parser("mjc-liberal-board", help="명지 교양 교육과정표 PDF + 교과목 소개 → data/raw/mjc/liberal/")
    lb.add_argument("--out", default=str(ROOT / "data/raw/mjc/liberal"))
    lv = sub.add_parser("mjc-liberal", help="교양 원본 → data/liberal/mjc.json + _report_mjc.json")
    lv.add_argument("--raw", default=str(ROOT / "data/raw/mjc/liberal"))
    lv.add_argument("--units", default=str(ROOT / "data/schools/mjc_units.json"))
    lv.add_argument("--aliases", default=str(ROOT / "data/dict/mjc_liberal_units.json"))
    lv.add_argument("--limits", default=str(ROOT / "data/dict/mjc_liberal_limits.json"))     # C43 제외 · 안내
    lv.add_argument("--timetable", default=str(ROOT / "data/dict/mjc_liberal_timetable.json"))   # 교양표 없는 해의 시간표 과목
    lv.add_argument("--out", default=str(ROOT / "data/liberal"))
    nt = sub.add_parser("mjc-notices", help="명지 공지사항 · 학사공지 · 학사일정 → data/notices/mjc/ (DATA-02)")
    nt.add_argument("--since", help="이 날짜 이후 글 (YYYY-MM-DD). 없으면 --days")
    nt.add_argument("--days", type=int, default=180)
    nt.add_argument("--years", type=int, nargs="*", help="학사일정 학년도 (기본: 올해)")
    nt.add_argument("--out", default=str(ROOT / "data/notices/mjc"))
    nt.add_argument("--raw", default=str(ROOT / "data/raw/mjc/notices"))
    a = p.parse_args(argv)
    load_env(ROOT / ".env")
    step = {"mjc-notices": step_mjc_notices, "mjc-board": step_mjc_board, "mjc-curricula": step_mjc_curricula, "mjc-liberal-board": step_mjc_liberal_board, "mjc-liberal": step_mjc_liberal, "mjc-faculty": step_mjc_faculty, "links": step_links, "ncs": step_ncs, "moe-descriptions": step_moe_descriptions, "qnet-criteria": step_qnet_criteria, "qnet-eligibility": step_qnet_eligibility, "qnet-list": step_qnet_list, "qnet-info": step_qnet_info, "qnet-schedule-certs": step_qnet_schedule_certs, "qnet-schedule": step_qnet_schedule, "kdata-schedule": step_kdata_schedule, "toeic-schedule": step_toeic_schedule}[a.step]
    try:
        step(a)
    except qnet.QnetError as e:
        raise SystemExit(f"Q-Net 오류 — 이번 단계 산출물은 쓰지 않았습니다: {e}") from e
    except (kdata.KDataError, toeic.ToeicError) as e:
        raise SystemExit(f"일정 변환 실패 — 이번 단계 산출물은 쓰지 않았습니다: {e}") from e


if __name__ == "__main__":
    main()
