"""data/ 파일 → PostgreSQL 적재. 다시 돌려도 같은 결과(멱등)이고 사용자 데이터는 건드리지 않는다.

    docker compose run --rm app python -m pipeline.load

- 기준·자격 데이터는 자연키로 upsert (round_id·subject_id 같은 대리키가 재적재 후에도 유지된다)
- 학과 페이지 자격 해석(dept_profile_certs)만 학과별로 지우고 다시 넣는다 (외부 참조 없음)
"""

import json
import os
from datetime import date
from pathlib import Path

from psycopg.types.range import Range
from sqlalchemy import Engine, create_engine, delete, select, tuple_
from sqlalchemy.dialects.postgresql import insert

from pipeline.certs import build_index, resolve_many
from pipeline import liberal
from pipeline.env import load_env
from pipeline.ids import course_slug
from pipeline.ladders import build_ladders, certs_from_entries
from pipeline.normalize import norm
from server.db.models import SchoolNotice
from server.db.models import (CertAlias, Certification, Course, CourseExamSubjectLink, Curriculum, Department,
                              DeptProfile, DeptProfileCert, ExamRound, ExamSubject, GradeEligibility, GradRule, School, User,
                              UserCourse)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
# 시험 회차 파일 → exam_rounds.source. 출처마다 따로 지운다(한 출처 파일이 줄어도 다른 출처 회차는 그대로)
ROUND_SOURCES = [("qnet_schedule_*.json", "qnet_api"),       # Q-Net 시험일정 API
                 ("kdata_schedule_*.json", "kdata_file"),    # 데이터자격검정 일정 파일(공공데이터포털 15062838)
                 ("toeic_schedule.json", "toeic_page"),      # 한국TOEIC위원회 시험일정 페이지(지난 회차 누적)
                 ("moel_plan_*.json", "moel_plan")]          # 고용노동부 국가기술자격 검정시행계획(PDF에서 손으로 옮김)


def _json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _upsert(conn, model, rows: list[dict], keys: list[str]) -> None:
    if not rows:
        return
    stmt = insert(model).values(rows)
    update = {c: stmt.excluded[c] for c in rows[0] if c not in keys}
    conn.execute(stmt.on_conflict_do_update(index_elements=keys, set_=update) if update
                 else stmt.on_conflict_do_nothing(index_elements=keys))


def _range(r: list[str] | None) -> Range | None:
    return Range(date.fromisoformat(r[0]), date.fromisoformat(r[1]), bounds="[]") if r else None


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def _cert_dict() -> list[dict]:
    return [e for f in sorted((DATA / "dict").glob("certifications*.json")) for e in _json(f)]


def load_notices(conn, school: str, notices: list[dict], schedule: list[dict]) -> dict:
    """공지 · 학사일정(DATA-02) → school_notices. 공지는 (출처, 글 번호)로 덮어쓰고 수집 범위 밖의 옛 글은 남긴다.
    학사일정은 파일이 전부라 파일에 없는 것은 지운다. 첨부 파일 이름은 본문 끝에 붙여 같이 검색되게 한다."""
    def body(n: dict) -> str:
        att = f"첨부: {', '.join(n['attachments'])}" if n.get("attachments") else ""
        return "\n".join(x for x in (n.get("body") or "", att) if x)

    rows = [{"school_id": school, "source": n["source"], "data_idx": n["data_idx"], "title": n["title"], "body": body(n),
             "url": n.get("url"), "posted_on": _d(n.get("posted_on")), "starts_on": _d(n.get("starts_on")),
             "ends_on": _d(n.get("ends_on")), "author": n.get("author")} for n in [*notices, *schedule]]
    for i in range(0, len(rows), 500):
        _upsert(conn, SchoolNotice, rows[i:i + 500], ["school_id", "source", "data_idx"])
    gone = conn.execute(delete(SchoolNotice).where(
        SchoolNotice.school_id == school, SchoolNotice.source == "schedule",
        SchoolNotice.data_idx.not_in([s["data_idx"] for s in schedule]))) if schedule else None
    return {"notices": len(notices), "schedule_items": len(schedule), "stale_schedule_removed": gone.rowcount if gone else 0}


def load_all(engine: Engine, school: str = "mjc") -> dict:
    cur_dir, prof_dir = DATA / "curricula" / school, DATA / "depts" / school
    entries = _cert_dict()
    index = build_index(entries)
    qinfo = _json(DATA / "exam" / "qnet_info.json") if (DATA / "exam" / "qnet_info.json").exists() else {}
    moe = DATA / "descriptions" / f"{school}_moe.json"
    descs = _json(moe)["courses"] if moe.exists() else {}
    lib_file = DATA / "liberal" / f"{school}.json"            # 교양 교육과정표 (DATA-05, pipeline.run mjc-liberal)
    lib = _json(lib_file) if lib_file.exists() else None
    open_file = DATA / "dict" / f"{school}_open_courses.json"   # 통합전공교과 — 공개 표에 없어 사람이 확인한 것 (11-15)
    opens = _json(open_file) if open_file.exists() else None
    stats: dict[str, int] = {}

    with engine.begin() as c:
        # 학교 · 졸업요건
        sc = _json(DATA / "schools" / f"{school}.json")
        _upsert(c, School, [{k: sc[k] for k in ("school_id", "name", "school_type", "email_domains", "status")}],
                ["school_id"])
        rules = [{
            "school_id": school, "program": g.get("program", "regular"), "years": g["years"],
            "entry_year_from": g["entry_year_from"],
            "entry_year_to": g["entry_year_to"], "major_min": g.get("major_min"), "liberal_min": g.get("liberal_min"),
            "liberal_required_min": g.get("liberal_required_min"), "min_semesters": g.get("min_semesters"),
            "judged": g["judged"], "required_courses": g.get("required_courses", []),
            "advisory": g.get("advisory", []), "source": g["source"], "checked_at": _d(g["checked_at"]),
        } for g in sc["grad_rules"]]
        rule_keys = ["school_id", "program", "years", "entry_year_from"]
        _upsert(c, GradRule, rules, rule_keys)
        # 파일에서 사라진 규칙은 지운다 — 남으면 입학년도 구간이 겹쳐 옛 규칙이 붙는다 (11-02 2026~ → 2022~)
        kept = {tuple(r[k] for k in rule_keys) for r in rules}
        stale = [rid for rid, *key in c.execute(select(GradRule.rule_id, *(getattr(GradRule, k) for k in rule_keys))
                                                 .where(GradRule.school_id == school)) if tuple(key) not in kept]
        if stale:
            c.execute(delete(GradRule).where(GradRule.rule_id.in_(stale)))
        stats["stale_grad_rules_removed"] = len(stale)

        # 학과 소개 페이지
        profiles = [_json(f) for f in sorted(prof_dir.glob("[A-Z][0-9][0-9].json"))]
        _upsert(c, DeptProfile, [{
            "school_id": school, "code": p["code"], "dept_name": p["dept_name"], "url": p["url"],
            "careers_text": p.get("careers_text"), "talent_types": p.get("talent_types", []),
            "talent_text": p.get("talent_text"), "partners": p.get("partners", []),
            "certificates_note": p.get("certificates_note", []), "missing_sections": p.get("missing_sections", []),
        } for p in profiles], ["school_id", "code"])

        # 학과 · 교육과정 · 과목 (최근 입학년도 표기를 학과명으로)
        links = _json(prof_dir / "_links.json")
        curs = sorted((_json(f) for f in cur_dir.glob("*/*/*.json")), key=lambda x: x["entry_year"])
        depts = {x["dept_id"]: x for x in curs}
        _upsert(c, Department, [{
            "dept_id": d, "school_id": school, "name": x["dept_name"], "program": x["program"],
            "years": x["years"], "profile_code": links.get(d),
        } for d, x in sorted(depts.items())], ["dept_id"])
        n_courses = n_required = n_liberal = n_lib_skipped = n_open = 0
        made: dict[int, set[str]] = {}          # 교육과정별로 이번에 넣은 과목 — 나머지는 아래에서 지운다
        required = list({r["name"]: r for g in sc["grad_rules"] for r in g.get("required_courses", [])}.values())
        for x in curs:
            _upsert(c, Curriculum, [{"dept_id": x["dept_id"], "entry_year": x["entry_year"], "source": x["source"]}],
                    ["dept_id", "entry_year"])
            cid = c.execute(Curriculum.__table__.select().with_only_columns(Curriculum.curriculum_id)
                            .where(Curriculum.dept_id == x["dept_id"], Curriculum.entry_year == x["entry_year"])
                            ).scalar_one()
            rows = [{
                "curriculum_id": cid, "course_id": co["course_id"], "name": co["name"], "year": co["year"],
                "semester": co["semester"], "session": co.get("session"),
                "offered_semesters": co.get("offered_semesters", []), "credits": co["credits"],
                "category": co["category"], "teaching": co.get("teaching", False),
                "theory_hours": co.get("theory_hours"), "practice_hours": co.get("practice_hours"),
                "ncs": co.get("ncs", False), "field_based": co.get("field_based", False),
                "talent_type": co.get("talent_type"),
                "description": (descs.get(co["course_id"]) or {}).get("description"),
            } for co in x["courses"]]
            _upsert(c, Course, rows, ["curriculum_id", "course_id"])
            n_courses += len(rows)
            made[cid] = {r["course_id"] for r in rows}
            have = {course_slug(co["name"]) for co in x["courses"]}
            # 교양 교육과정표 — 공통 교양은 재학 중 열린 학년도의 것(학기 미정), 학과 교양은 그 학년 · 학기(liberal.assign).
            # 학과 교육과정에 같은 이름이 있으면 그 과목을 둔다
            if lib is not None:
                lib_rows, skipped = liberal.assign(lib, x)
                _upsert(c, Course, [{"curriculum_id": cid, **r} for r in lib_rows], ["curriculum_id", "course_id"])
                n_liberal += len(lib_rows)
                n_lib_skipped += len(skipped)
                made[cid] |= {r["course_id"] for r in lib_rows}
                have |= {course_slug(r["name"]) for r in lib_rows}
            if opens is not None:
                open_rows = [r for r in liberal.assign_open(opens, x) if course_slug(r["name"]) not in have]
                _upsert(c, Course, [{"curriculum_id": cid, **r} for r in open_rows], ["curriculum_id", "course_id"])
                n_open += len(open_rows)
                made[cid] |= {r["course_id"] for r in open_rows}
                have |= {course_slug(r["name"]) for r in open_rows}
            # 결정 13 · #71 jp 답 — 지정 교양필수는 교과과정표에 없어 학기 미정 교양 과목으로 넣는다(교양표에 이미 있으면 그것).
            # 졸업요건이 일반 학과에만 붙으므로(BE-09) 전공심화에는 넣지 않는다
            if x["program"] == "regular":
                extra = [{"curriculum_id": cid, "course_id": f"{x['dept_id']}-{r['name']}", "name": r["name"],
                          "year": None, "semester": None, "credits": r["credits"], "category": r["category"]}
                         for r in required if course_slug(r["name"]) not in have]
                _upsert(c, Course, extra, ["curriculum_id", "course_id"])
                n_required += len(extra)
                made[cid] |= {r["course_id"] for r in extra}
        stats["courses"] = n_courses
        stats["required_courses"] = n_required
        stats["liberal_courses"] = n_liberal
        stats["liberal_skipped_same_name"] = n_lib_skipped
        stats["open_courses"] = n_open
        # 파일에서 사라진 과목(교양표에서 뺀 학점교류 · 컴퓨터활용기초 등, C43)은 지운다.
        # 학생이 체크했거나 사람 확인 연결이 걸린 과목은 남기고 보고한다(지우면 이수 학점 · 연결이 끊긴다)
        stale = [(k, i) for k, i in c.execute(select(Course.curriculum_id, Course.course_id)
                                              .where(Course.curriculum_id.in_(list(made))))
                 if i not in made[k]]
        ids = {i for _, i in stale}
        held_ids = (set(c.execute(select(UserCourse.course_id).where(UserCourse.course_id.in_(ids))).scalars())
                    | set(c.execute(select(CourseExamSubjectLink.course_id).where(
                        CourseExamSubjectLink.basis == "human", CourseExamSubjectLink.course_id.in_(ids))).scalars())
                    ) if ids else set()
        drop = [(k, i) for k, i in stale if i not in held_ids]
        if drop:
            c.execute(delete(Course).where(tuple_(Course.curriculum_id, Course.course_id).in_(drop)))
        stats["stale_courses_removed"] = len(drop)
        stats["stale_courses_kept"] = len(stale) - len(drop)

        # 자격 · 별칭 · 시험과목
        named = [e for e in entries if e.get("name")]
        ladders = build_ladders(certs_from_entries(entries))
        _upsert(c, Certification, [{
            "cert_id": e["cert_id"], "name": e["name"], "source": e["source"], "kind": e["kind"],
            "grade": e.get("grade"), "qnet_jmcd": e.get("qnet_jmcd"), "oblig_fld": e.get("oblig_fld"),
            "md_oblig_fld": e.get("md_oblig_fld"), "issuer": e.get("issuer"),
            "issuer_checked": e.get("issuer_checked", e["source"].startswith("qnet")),
            "related_depts": (qinfo.get(e["cert_id"]) or {}).get("related_depts"), "note": e.get("note"),
            "ladder_key": ladders.get(e["cert_id"]),
        } for e in named], ["cert_id"])
        stats["certifications"] = len(named)
        stats["cert_ladders"] = len(set(ladders.values()))
        # 등급별 응시 조건 (Q-Net 응시자격별 안내 원문 — pipeline.run qnet-eligibility). 서비스분야는 cert 등급명 '서비스'
        el_file = DATA / "exam" / "qnet_eligibility.json"
        if el_file.exists():
            el = _json(el_file)
            rows = [{
                "grade": "서비스" if g == "서비스분야" else g, "intro": v.get("intro"), "unrestricted": v.get("unrestricted", False),
                "paths": v.get("paths", []), "definitions": v.get("definitions", []), "summary": v.get("summary"),
                "text": v.get("text"), "source_url": v["source"]["url"], "source_sha256": v["source"]["sha256"],
                "checked_at": _d(el["checked_at"]),
            } for g, v in el["grades"].items()]
            _upsert(c, GradeEligibility, rows, ["grade"])
            c.execute(delete(GradeEligibility).where(GradeEligibility.grade.not_in([r["grade"] for r in rows])))
            stats["grade_eligibility"] = len(rows)
        aliases = {norm(a): {"alias_norm": norm(a), "cert_id": e["cert_id"], "basis": e.get("basis", "manual")}
                   for e in entries for a in e.get("aliases", [])}
        _upsert(c, CertAlias, list(aliases.values()), ["alias_norm"])
        from pipeline import subjects as exam
        allsub, _ = exam.load(DATA / "exam")
        named_ids = {e["cert_id"] for e in named}
        subj_rows = [{"cert_id": cid, "phase": phase, "ord": i, "name": name, "source": v["source"]}
                     for cid, v in allsub.items() if cid in named_ids for phase in ("written", "practical")
                     for i, name in enumerate(v[phase], 1)]
        _upsert(c, ExamSubject, subj_rows, ["cert_id", "phase", "ord"])
        # 파일에서 사라진 시험과목(과목 수가 줄었거나 이름 파싱이 바뀜)은 지운다 — 사람 확인 연결이 걸린 것만 남기고 보고
        want = {(r["cert_id"], r["phase"], r["ord"]) for r in subj_rows}
        human_sids = set(c.execute(select(CourseExamSubjectLink.subject_id)
                                   .where(CourseExamSubjectLink.basis == "human")).scalars())
        stale = [sid for sid, cid, ph, o in c.execute(
            select(ExamSubject.subject_id, ExamSubject.cert_id, ExamSubject.phase, ExamSubject.ord)
            .where(ExamSubject.phase.in_(("written", "practical")))) if (cid, ph, o) not in want]
        drop = [sid for sid in stale if sid not in human_sids]
        if drop:
            c.execute(delete(ExamSubject).where(ExamSubject.subject_id.in_(drop)))
        stats["exam_subjects"] = len(subj_rows)
        stats["stale_subjects_removed"] = len(drop)
        stats["stale_subjects_kept_for_human_links"] = len(stale) - len(drop)

        # 시험 회차 — 출처별 파일 (Q-Net 종목별 + 등급 단위 · 데이터자격검정 · 토익 · 검정시행계획).
        # Q-Net만 정기·빈자리 추가접수 두 행을 한 회차로 합친다 (pipeline.rounds). 나머지는 파일이 이미 한 회차 한 항목
        from pipeline.rounds import merge_extra_registration, round_key
        rounds: dict[str, dict] = {}
        qnet_years: set[tuple[str, int]] = set()     # Q-Net 종목 회차가 있는 (자격, 연도) — 검정시행계획보다 Q-Net이 정본
        for pattern, source in ROUND_SOURCES:
            for f in sorted((DATA / "exam").glob(pattern)):
                data = _json(f)
                for cid, rs in (data.items() if isinstance(data, dict) else [(None, data)]):
                    for r in (merge_extra_registration(rs) if source == "qnet_api" else rs):
                        if source == "qnet_api" and cid:
                            qnet_years.add((cid, r["impl_year"]))
                        elif source == "moel_plan" and (cid, r["impl_year"]) in qnet_years:
                            continue
                        key = round_key(cid, r)
                        rounds[key] = {
                            "round_key": key, "cert_id": cid,
                            "qualgb": r.get("qualgb"), "impl_year": r["impl_year"], "impl_seq": r["impl_seq"],
                            "description": r.get("description"), "written_reg": _range(r["written_reg"]),
                            "written_reg_extra": _range(r["written_reg_extra"]),
                            "written_exam": _range(r["written_exam"]), "written_pass": _d(r["written_pass"]),
                            "practical_reg": _range(r["practical_reg"]), "practical_exam": _range(r["practical_exam"]),
                            "practical_pass": _d(r["practical_pass"]), "source": source,
                        }
        _upsert(c, ExamRound, list(rounds.values()), ["round_key"])
        # 출처마다, 적재한 연도에서 파일에 없는 회차는 지운다 (user_certs.target_round_id는 SET NULL)
        stats["stale_rounds_removed"] = 0
        for _, source in ROUND_SOURCES:
            keys = [k for k, r in rounds.items() if r["source"] == source]
            years = {rounds[k]["impl_year"] for k in keys}
            if years:
                gone = c.execute(delete(ExamRound).where(ExamRound.source == source, ExamRound.impl_year.in_(years),
                                                         ExamRound.round_key.not_in(keys)))
                stats["stale_rounds_removed"] += gone.rowcount
        stats["exam_rounds"] = len(rounds)
        stats["exam_rounds_by_source"] = {s: sum(r["source"] == s for r in rounds.values()) for _, s in ROUND_SOURCES}

        # 학과 페이지 자격 문자열 해석 (학과별로 지우고 다시)
        c.execute(delete(DeptProfileCert).where(DeptProfileCert.school_id == school))
        rows = []
        for p in profiles:
            for i, raw in enumerate(p.get("certificates", []), 1):
                for cid in resolve_many(raw, index) or [None]:
                    rows.append({"school_id": school, "code": p["code"], "ord": i, "raw": raw, "cert_id": cid})
        if rows:
            c.execute(insert(DeptProfileCert).values(rows))
        stats["dept_profile_certs"] = len(rows)

        # 과목 ↔ 시험과목: 규칙 결과(basis 종류와 무관)는 이 학교 것만 지우고 파일 그대로 다시 — 사람 확인(basis='human')만 유지
        links_file = DATA / "links" / f"{school}_course_subject_links.json"
        links = _json(links_file) if links_file.exists() else []
        sid = {(cid, ph, o): s for cid, ph, o, s in c.execute(
            ExamSubject.__table__.select().with_only_columns(
                ExamSubject.cert_id, ExamSubject.phase, ExamSubject.ord, ExamSubject.subject_id))}
        school_courses = (Course.__table__.select().with_only_columns(Course.course_id)
                          .join(Curriculum.__table__).join(Department.__table__)
                          .where(Department.school_id == school))
        c.execute(delete(CourseExamSubjectLink).where(CourseExamSubjectLink.basis != "human",
                                                      CourseExamSubjectLink.course_id.in_(school_courses)))
        human = {(r.course_id, r.subject_id) for r in c.execute(
            CourseExamSubjectLink.__table__.select().where(CourseExamSubjectLink.basis == "human"))}
        rows, no_subject = {}, 0
        for l in links:
            ph, o = l["subject"].split(":")
            s = sid.get((l["cert_id"], ph, int(o)))
            if s is None:
                no_subject += 1
                continue
            if (l["course_id"], s) not in human:
                rows[(l["course_id"], s)] = {
                    "course_id": l["course_id"], "subject_id": s, "strength": l["strength"], "basis": l["basis"],
                    "evidence": {"matched": l["matched"], "dept_id": l["dept_id"],
                                 **({"criteria_matched": l["criteria_matched"]} if l.get("criteria_matched") else {}),
                                 **({"ncs": l["ncs"]} if l.get("ncs") else {})},
                    "confidence": l["confidence"]}
        if rows:
            c.execute(insert(CourseExamSubjectLink).values(list(rows.values())))
        stats["course_subject_links"] = len(rows)
        stats["human_links"] = len(human)
        if no_subject:
            stats["links_without_subject"] = no_subject     # 시험과목 표에 없는 연결 (파일과 DB가 어긋남)

        # 파일에서 사라진 학과·교육과정(서비스에서 뺀 학과, 이름 바뀐 학과)은 지운다 — 과목은 CASCADE, 규칙 연결은 위에서 지웠다.
        # 가입한 학생이 있거나 사람 확인 연결이 걸린 학과는 남기고 보고한다(지우면 사용자 데이터가 끊긴다)
        file_cur = {(x["dept_id"], x["entry_year"]) for x in curs}
        mine = c.execute(select(Curriculum.curriculum_id, Curriculum.dept_id, Curriculum.entry_year)
                         .join(Department, Department.dept_id == Curriculum.dept_id)
                         .where(Department.school_id == school)).all()
        gone_depts = set(c.execute(select(Department.dept_id).where(Department.school_id == school)).scalars()) - set(depts)
        users_in = set(c.execute(select(User.dept_id).where(User.dept_id.in_(gone_depts))).scalars()) if gone_depts else set()
        human_courses = select(CourseExamSubjectLink.course_id).where(CourseExamSubjectLink.basis == "human")
        held = set(c.execute(select(Curriculum.dept_id).join(Course, Course.curriculum_id == Curriculum.curriculum_id)
                             .where(Curriculum.dept_id.in_(gone_depts), Course.course_id.in_(human_courses))).scalars()
                   ) if gone_depts else set()
        drop_depts = gone_depts - users_in - held
        stale_cur = [cid for cid, d, y in mine if d in drop_depts or (d in depts and (d, y) not in file_cur)]
        if stale_cur:
            c.execute(delete(Curriculum).where(Curriculum.curriculum_id.in_(stale_cur)))
        if drop_depts:
            c.execute(delete(Department).where(Department.dept_id.in_(drop_depts)))
        stats["stale_depts_removed"] = len(drop_depts)
        stats["stale_depts_kept_for_users"] = len(users_in)
        stats["stale_depts_kept_for_human_links"] = len(held - users_in)
        # 파일에서 사라진 학과 페이지(서비스에서 뺀 프로그램)도 지운다 — 남은 학과가 가리키는 페이지는 지우지 않는다
        in_use = select(Department.profile_code).where(Department.school_id == school, Department.profile_code.is_not(None))
        gone_pages = c.execute(delete(DeptProfile).where(
            DeptProfile.school_id == school, DeptProfile.code.not_in([p["code"] for p in profiles]),
            DeptProfile.code.not_in(in_use)))
        stats["stale_profiles_removed"] = gone_pages.rowcount
        # 공지 · 학사일정 (DATA-02). notices.json은 Git에 없다(사람 이름이 나올 수 있음) — 파일이 있을 때만 넣는다
        nf, sf = DATA / "notices" / school / "notices.json", DATA / "notices" / school / "schedule.json"
        if nf.exists() or sf.exists():
            stats.update(load_notices(c, school, _json(nf)["notices"] if nf.exists() else [],
                                      _json(sf)["schedule"] if sf.exists() else []))
    return stats


def main() -> None:
    load_env(ROOT / ".env")
    stats = load_all(create_engine(os.environ["DATABASE_URL"]))
    print(" · ".join(f"{k} {v}" for k, v in stats.items()))


if __name__ == "__main__":
    main()
