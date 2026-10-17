"""data/ 파일 → PostgreSQL 적재. 다시 돌려도 같은 결과(멱등)이고 사용자 데이터는 건드리지 않는다.

    docker compose run --rm app python -m pipeline.load

- 기준·자격 데이터는 자연키로 upsert (round_id·subject_id 같은 대리키가 재적재 후에도 유지된다)
- 학과 페이지 자격 해석(dept_profile_certs)만 학과별로 지우고 다시 넣는다 (외부 참조 없음)
"""

import hashlib
import json
import os
from datetime import date
from pathlib import Path

from psycopg.types.range import Range
from sqlalchemy import Engine, create_engine, delete
from sqlalchemy.dialects.postgresql import insert

from pipeline.certs import build_index, resolve_many
from pipeline.env import load_env
from pipeline.normalize import norm
from server.db.models import (CertAlias, Certification, Course, CourseExamSubjectLink, Curriculum, Department,
                              DeptProfile, DeptProfileCert, ExamRound, ExamSubject, GradRule, School)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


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


def load_all(engine: Engine, school: str = "mjc") -> dict:
    cur_dir, prof_dir = DATA / "curricula" / school, DATA / "depts" / school
    entries = _cert_dict()
    index = build_index(entries)
    qinfo = _json(DATA / "exam" / "qnet_info.json") if (DATA / "exam" / "qnet_info.json").exists() else {}
    moe = DATA / "descriptions" / f"{school}_moe.json"
    descs = _json(moe)["courses"] if moe.exists() else {}
    stats: dict[str, int] = {}

    with engine.begin() as c:
        # 학교 · 졸업요건
        sc = _json(DATA / "schools" / f"{school}.json")
        _upsert(c, School, [{k: sc[k] for k in ("school_id", "name", "school_type", "email_domains", "status")}],
                ["school_id"])
        _upsert(c, GradRule, [{
            "school_id": school, "years": g["years"], "entry_year_from": g["entry_year_from"],
            "entry_year_to": g["entry_year_to"], "major_min": g.get("major_min"),
            "liberal_required_min": g.get("liberal_required_min"), "min_semesters": g.get("min_semesters"),
            "judged": g["judged"], "required_courses": g.get("required_courses", []),
            "advisory": g.get("advisory", []), "source": g["source"], "checked_at": _d(g["checked_at"]),
        } for g in sc["grad_rules"]], ["school_id", "years", "entry_year_from"])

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
        n_courses = 0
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
        stats["courses"] = n_courses

        # 자격 · 별칭 · 시험과목
        named = [e for e in entries if e.get("name")]
        _upsert(c, Certification, [{
            "cert_id": e["cert_id"], "name": e["name"], "source": e["source"], "kind": e["kind"],
            "grade": e.get("grade"), "qnet_jmcd": e.get("qnet_jmcd"), "oblig_fld": e.get("oblig_fld"),
            "md_oblig_fld": e.get("md_oblig_fld"), "issuer": e.get("issuer"),
            "issuer_checked": e.get("issuer_checked", e["source"].startswith("qnet")),
            "related_depts": (qinfo.get(e["cert_id"]) or {}).get("related_depts"), "note": e.get("note"),
        } for e in named], ["cert_id"])
        stats["certifications"] = len(named)
        aliases = {norm(a): {"alias_norm": norm(a), "cert_id": e["cert_id"], "basis": e.get("basis", "manual")}
                   for e in entries for a in e.get("aliases", [])}
        _upsert(c, CertAlias, list(aliases.values()), ["alias_norm"])
        from pipeline import subjects as exam
        allsub, _ = exam.load(DATA / "exam")
        _upsert(c, ExamSubject, [{
            "cert_id": cid, "phase": phase, "ord": i, "name": name, "source": v["source"],
        } for cid, v in allsub.items() if cid in {e["cert_id"] for e in named} for phase in ("written", "practical")
            for i, name in enumerate(v[phase], 1)], ["cert_id", "phase", "ord"])

        # 시험 회차 (종목별 + 등급 단위)
        rounds = []
        for f in sorted((DATA / "exam").glob("qnet_schedule_*.json")):
            data = _json(f)
            pairs = ([(cid, r) for cid, rs in data.items() for r in rs] if isinstance(data, dict)
                     else [(None, r) for r in data])
            for cid, r in pairs:
                key = json.dumps([cid, r], ensure_ascii=False, sort_keys=True)
                rounds.append({
                    "round_key": hashlib.sha256(key.encode()).hexdigest()[:40], "cert_id": cid,
                    "qualgb": r.get("qualgb"), "impl_year": r["impl_year"], "impl_seq": r["impl_seq"],
                    "description": r.get("description"), "written_reg": _range(r["written_reg"]),
                    "written_exam": _range(r["written_exam"]), "written_pass": _d(r["written_pass"]),
                    "practical_reg": _range(r["practical_reg"]), "practical_exam": _range(r["practical_exam"]),
                    "practical_pass": _d(r["practical_pass"]), "source": "qnet_api",
                })
        _upsert(c, ExamRound, list({r["round_key"]: r for r in rounds}.values()), ["round_key"])
        stats["exam_rounds"] = len(rounds)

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

        # 과목 ↔ 시험과목 (키워드 규칙 결과만 지우고 다시 — 사람이 확인한 연결(basis='human')은 유지)
        links_file = DATA / "links" / f"{school}_course_subject_links.json"
        links = _json(links_file) if links_file.exists() else []
        sid = {(cid, ph, o): s for cid, ph, o, s in c.execute(
            ExamSubject.__table__.select().with_only_columns(
                ExamSubject.cert_id, ExamSubject.phase, ExamSubject.ord, ExamSubject.subject_id))}
        c.execute(delete(CourseExamSubjectLink).where(CourseExamSubjectLink.basis.like("keyword%")))
        human = {(r.course_id, r.subject_id) for r in c.execute(CourseExamSubjectLink.__table__.select())}
        rows = {}
        for l in links:
            ph, o = l["subject"].split(":")
            s = sid.get((l["cert_id"], ph, int(o)))
            if s and (l["course_id"], s) not in human:
                rows[(l["course_id"], s)] = {
                    "course_id": l["course_id"], "subject_id": s, "strength": l["strength"], "basis": l["basis"],
                    "evidence": {"matched": l["matched"], "dept_id": l["dept_id"],
                                 **({"criteria_matched": l["criteria_matched"]} if l.get("criteria_matched") else {}),
                                 **({"ncs": l["ncs"]} if l.get("ncs") else {})},
                    "confidence": l["confidence"]}
        if rows:
            c.execute(insert(CourseExamSubjectLink).values(list(rows.values())))
        stats["course_subject_links"] = len(rows)
    return stats


def main() -> None:
    load_env(ROOT / ".env")
    stats = load_all(create_engine(os.environ["DATABASE_URL"]))
    print(" · ".join(f"{k} {v}" for k, v in stats.items()))


if __name__ == "__main__":
    main()
