"""과목 ↔ 시험과목 연결 검토표 (평가 지표 M4: 정밀도·재현율).

    uv run python -m pipeline.review make  --depts mjc-itc mjc-mjcs mjc-electrical
    uv run python -m pipeline.review score data/eval/link_review_2026-10-16.xlsx

시트
  연결검토  우리가 만든 연결마다 정답(O/X/?) → 정밀도
  빠진연결  시험과목마다 '이 과목도 도움 된다'는 과목명(쉼표) → 재현율
  학과과목  참고용 과목 목록
채점 결과의 O와 빠진 과목은 data/links/human_review.json으로 저장 → 적재 시 사람 확인(confirmed) 연결이 된다.
"""

import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from pipeline.normalize import norm

ROOT = Path(__file__).resolve().parent.parent
REVIEW_COLS = ["dept_id", "학과", "학년", "학기", "과목", "자격증", "구분", "시험과목", "우리판정", "근거키워드",
               "NCS근거", "정답(O/X/?)", "메모", "course_id", "cert_id", "subject"]
MISSING_COLS = ["dept_id", "학과", "자격증", "구분", "시험과목", "현재 연결된 과목", "추가로 도움 되는 과목(쉼표)",
                "cert_id", "subject"]


def ncs_cell(link: dict) -> str:
    """NCS 교차 확인 근거를 사람이 읽는 한 줄로."""
    e = link.get("ncs")
    if not e:
        return "대상 아님"
    parts = []
    if e["units"]:
        parts.append("능력단위: " + ", ".join(e["units"]))
    elif e["units_description"]:
        parts.append("설명에 능력단위: " + ", ".join(e["units_description"]))
    parts.append(("세분류 일치" if e["subclass"] else "세분류 불일치") if e["talent_mapped"] else "유형 사전 없음")
    return " / ".join(parts)


def _ratio(a: int, b: int) -> float | None:
    return round(a / b, 3) if b else None


def score(links: list[dict], verdicts: list[dict], missing: list[dict], course_names: dict) -> dict:
    """verdicts: 연결검토 행(verdict O/X/?), missing: 빠진연결 행(courses 쉼표 문자열), course_names: {dept: {과목명: course_id}}"""
    judged = [v for v in verdicts if v["verdict"] in ("O", "X")]
    ok = [v for v in judged if v["verdict"] == "O"]
    confirmed = [{"course_id": v["course_id"], "cert_id": v["cert_id"], "subject": v["subject"], "verdict": v["verdict"],
                  "source": "review"} for v in judged]
    unknown, n_missing = [], 0
    for m in missing:
        names = {norm(k): cid for k, cid in course_names.get(m["dept_id"], {}).items()}
        for raw in (x.strip() for x in (m.get("courses") or "").split(",")):
            if not raw:
                continue
            cid = names.get(norm(raw))
            if cid is None:
                unknown.append(raw)
                continue
            n_missing += 1
            confirmed.append({"course_id": cid, "cert_id": m["cert_id"], "subject": m["subject"], "verdict": "O",
                              "source": "missing"})
    by = defaultdict(lambda: {"judged": 0, "correct": 0, "missing": 0})
    for v in judged:
        by[v["dept_id"]]["judged"] += 1
        by[v["dept_id"]]["correct"] += v["verdict"] == "O"
    for c in confirmed:
        if c["source"] == "missing":
            dept = next(m["dept_id"] for m in missing if m["cert_id"] == c["cert_id"] and m["subject"] == c["subject"])
            by[dept]["missing"] += 1
    return {
        "links": len(links), "judged": len(judged), "correct": len(ok), "precision": _ratio(len(ok), len(judged)),
        "missing": n_missing, "recall": _ratio(len(ok), len(ok) + n_missing),
        "by_dept": {d: {**v, "precision": _ratio(v["correct"], v["judged"]),
                        "recall": _ratio(v["correct"], v["correct"] + v["missing"])} for d, v in sorted(by.items())},
        "unknown_course_names": unknown, "confirmed": confirmed,
    }


def _load_context(depts: list[str]):
    links = [l for l in json.loads((ROOT / "data/links/mjc_course_subject_links.json").read_text(encoding="utf-8"))
             if l["dept_id"] in depts]
    courses, names = {}, defaultdict(dict)       # course_id → 최신 입학년도 기준 정보
    for f in sorted((ROOT / "data/curricula/mjc").glob("*/*/*.json")):
        cur = json.loads(f.read_text(encoding="utf-8"))
        if cur["dept_id"] not in depts:
            continue
        for co in cur["courses"]:
            courses[co["course_id"]] = {**co, "dept_name": cur["dept_name"], "entry_year": cur["entry_year"]}
            names[cur["dept_id"]][co["name"]] = co["course_id"]
    info = json.loads((ROOT / "data/exam/qnet_info.json").read_text(encoding="utf-8"))
    certs = {c["cert_id"]: c["name"] for f in (ROOT / "data/dict").glob("certifications*.json")
             for c in json.loads(f.read_text(encoding="utf-8")) if c.get("name")}
    return links, courses, names, info, certs


def make(depts: list[str], out: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    links, courses, names, info, certs = _load_context(depts)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "연결검토"
    ws.append(REVIEW_COLS)
    phase_ko = {"written": "필기", "practical": "실기"}
    for l in sorted(links, key=lambda l: (l["dept_id"], l["cert_id"], l["subject"], courses[l["course_id"]]["year"] or 0)):
        co = courses[l["course_id"]]
        ph = l["subject"].split(":")[0]
        ws.append([l["dept_id"], co["dept_name"], co["year"], co["semester"], co["name"], certs.get(l["cert_id"]),
                   phase_ko[ph], l["subject_name"], "핵심" if l["strength"] == "core" else "보조",
                   ", ".join(l["matched"]), ncs_cell(l), "", "", l["course_id"], l["cert_id"], l["subject"]])
    dv = DataValidation(type="list", formula1='"O,X,?"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"L2:L{ws.max_row}")

    ms = wb.create_sheet("빠진연결")
    ms.append(MISSING_COLS)
    linked = defaultdict(list)
    for l in links:
        linked[(l["dept_id"], l["cert_id"], l["subject"])].append(courses[l["course_id"]]["name"])
    pairs = sorted({(l["dept_id"], l["cert_id"]) for l in links})
    for d, cid in pairs:
        for ph in ("written", "practical"):
            for i, sname in enumerate(info.get(cid, {}).get("subjects", {}).get(ph, []), 1):
                key = (d, cid, f"{ph}:{i}")
                ms.append([d, next(c["dept_name"] for c in courses.values() if c["course_id"].startswith(d + "-")),
                           certs.get(cid), phase_ko[ph], sname, ", ".join(sorted(set(linked.get(key, [])))), "",
                           cid, f"{ph}:{i}"])

    cs = wb.create_sheet("학과과목")
    cs.append(["dept_id", "학년", "학기", "과목", "course_id"])
    for c in sorted(courses.values(), key=lambda c: (c["course_id"].rsplit("-", 1)[0], c["year"] or 0, c["semester"] or 0)):
        dept = next(d for d in depts if c["course_id"].startswith(d + "-"))
        cs.append([dept, c["year"], c["semester"], c["name"], c["course_id"]])

    head = PatternFill("solid", fgColor="DDEBF7")
    for sheet in wb.worksheets:
        for cell in sheet[1]:
            cell.font, cell.fill = Font(bold=True), head
        sheet.freeze_panes = "A2"
    ws.column_dimensions["E"].width = ws.column_dimensions["H"].width = 24
    ws.column_dimensions["K"].width = 36
    ms.column_dimensions["F"].width = ms.column_dimensions["G"].width = 40
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def score_file(path: Path) -> dict:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True)
    rows = list(wb["연결검토"].iter_rows(values_only=True))
    h = rows[0]
    verdicts = [{"dept_id": r[h.index("dept_id")], "course_id": r[h.index("course_id")], "cert_id": r[h.index("cert_id")],
                 "subject": r[h.index("subject")],
                 "verdict": str(r[h.index("정답(O/X/?)")] or "").strip().upper().replace("0", "O")} for r in rows[1:]]
    mrows = list(wb["빠진연결"].iter_rows(values_only=True))
    mh = mrows[0]
    missing = [{"dept_id": r[mh.index("dept_id")], "cert_id": r[mh.index("cert_id")], "subject": r[mh.index("subject")],
                "courses": r[mh.index("추가로 도움 되는 과목(쉼표)")]} for r in mrows[1:]]
    depts = sorted({v["dept_id"] for v in verdicts})
    links, _, names, _, _ = _load_context(depts)
    return score(links, verdicts, missing, names)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="pipeline.review")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--depts", nargs="+", default=["mjc-itc", "mjc-mjcs", "mjc-electrical"])
    m.add_argument("--out", default=str(ROOT / f"data/eval/link_review_{date.today()}.xlsx"))
    s = sub.add_parser("score")
    s.add_argument("path")
    a = p.parse_args(argv)
    if a.cmd == "make":
        print(make(a.depts, Path(a.out)))
    else:
        r = score_file(Path(a.path))
        (ROOT / "data/links/human_review.json").write_text(
            json.dumps(r.pop("confirmed"), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out = ROOT / "data/eval" / (Path(a.path).stem + "_score.json")
        out.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: r[k] for k in ("judged", "correct", "precision", "missing", "recall")}, ensure_ascii=False))
        print("학과별", json.dumps(r["by_dept"], ensure_ascii=False))
        if r["unknown_course_names"]:
            print("못 찾은 과목명:", r["unknown_course_names"])


if __name__ == "__main__":
    main()
