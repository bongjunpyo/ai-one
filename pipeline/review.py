"""과목 ↔ 시험과목 연결 검토표 (평가 지표 M4: 정밀도·재현율).

    uv run python -m pipeline.review make  --depts mjc-itc mjc-adv-itc
    uv run python -m pipeline.review score data/eval/link_review_2026-10-16.xlsx

시트
  연결검토  우리가 만든 연결마다 정답(O/X/?) → 정밀도
  빠진연결  시험과목마다 '이 과목도 도움 된다'는 과목명(쉼표) → 재현율
  학과과목  참고용 과목 목록
채점하면 판정(O·X, verdict 필드)과 빠진 과목을 data/links/human_review.json에 저장한다.
이 파일을 DB 사람 확인 연결(basis='human')로 적재하는 단계는 아직 없다 — 다음 작업.
"""

import argparse
import json
import re
import unicodedata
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


_VERDICT = {"O": "O", "0": "O", "○": "O", "◯": "O", "X": "X", "×": "X", "✕": "X", "?": "?", "？": "?"}


def parse_verdict(v) -> str | None:
    """엑셀 칸 → 'O' | 'X' | '?' | ''(빈칸). 모르는 표기는 None (조용히 버리지 않고 보고한다).
    숫자 0으로 저장된 칸, ○·× 같은 기호, 소문자도 받는다."""
    if v is None:
        return ""
    t = unicodedata.normalize("NFKC", str(v)).strip().upper()
    return "" if t == "" else _VERDICT.get(t)


def _ratio(a: int, b: int) -> float | None:
    return round(a / b, 3) if b else None


def score(links: list[dict], verdicts: list[dict], missing: list[dict], course_names: dict) -> dict:
    """verdicts: 연결검토 행(verdict O/X/?), missing: 빠진연결 행(courses 쉼표 문자열), course_names: {dept: {과목명: course_id}}"""
    judged = [v for v in verdicts if v["verdict"] in ("O", "X")]
    ok = [v for v in judged if v["verdict"] == "O"]
    confirmed = [{"course_id": v["course_id"], "cert_id": v["cert_id"], "subject": v["subject"], "verdict": v["verdict"],
                  "source": "review"} for v in judged]
    linked = {(l["course_id"], l["cert_id"], l["subject"]) for l in links}
    by = defaultdict(lambda: {"judged": 0, "correct": 0, "missing": 0})
    unknown, already, seen = [], [], set()
    for m in missing:
        names = {norm(k): cid for k, cid in course_names.get(m["dept_id"], {}).items()}
        cell = unicodedata.normalize("NFKC", str(m.get("courses") or ""))
        for raw in (x.strip() for x in re.split(r"[,、;\n]", cell)):
            if not raw:
                continue
            cid = names.get(norm(raw))
            if cid is None:
                unknown.append(raw)
                continue
            key = (cid, m["cert_id"], m["subject"])
            if key in linked:                       # 이미 우리 연결에 있는 과목 → 빠진 것이 아니다
                already.append(raw)
                continue
            if key in seen:
                continue
            seen.add(key)
            by[m["dept_id"]]["missing"] += 1
            confirmed.append({"course_id": cid, "cert_id": m["cert_id"], "subject": m["subject"], "verdict": "O",
                              "source": "missing"})
    for v in judged:
        by[v["dept_id"]]["judged"] += 1
        by[v["dept_id"]]["correct"] += v["verdict"] == "O"
    n_missing = len(seen)
    return {
        "links": len(links), "judged": len(judged), "correct": len(ok), "precision": _ratio(len(ok), len(judged)),
        "missing": n_missing, "recall": _ratio(len(ok), len(ok) + n_missing),
        "by_dept": {d: {**v, "precision": _ratio(v["correct"], v["judged"]),
                        "recall": _ratio(v["correct"], v["correct"] + v["missing"])} for d, v in sorted(by.items())},
        "unknown_course_names": unknown, "already_linked_names": already, "confirmed": confirmed,
    }


def _load_context(depts: list[str]):
    links = [l for l in json.loads((ROOT / "data/links/mjc_course_subject_links.json").read_text(encoding="utf-8"))
             if l["dept_id"] in depts]
    courses, names = {}, defaultdict(dict)       # course_id → 최신 입학년도 기준 정보 (학과는 id 앞부분이 아니라 파일에서)
    for f in sorted((ROOT / "data/curricula/mjc").glob("*/*/*.json")):
        cur = json.loads(f.read_text(encoding="utf-8"))
        if cur["dept_id"] not in depts:
            continue
        for co in cur["courses"]:
            courses[co["course_id"]] = {**co, "dept_id": cur["dept_id"], "dept_name": cur["dept_name"],
                                        "entry_year": cur["entry_year"]}
            names[cur["dept_id"]][co["name"]] = co["course_id"]
    from pipeline import subjects as exam
    from pipeline.run import load_dept_certs
    info, _ = exam.load(ROOT / "data/exam")
    certs = {c["cert_id"]: c["name"] for f in (ROOT / "data/dict").glob("certifications*.json")
             for c in json.loads(f.read_text(encoding="utf-8")) if c.get("name")}
    dept_certs = {d: v for d, v in load_dept_certs(ROOT / "data/dict", ROOT / "data/depts/mjc").items() if d in depts}
    return links, courses, names, info, certs, dept_certs


def make(depts: list[str], out: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    links, courses, names, info, certs, dept_certs = _load_context(depts)
    dept_names = {c["dept_id"]: c["dept_name"] for c in courses.values()}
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
    dv = DataValidation(type="list", formula1='"O,X,?"', allow_blank=True, showErrorMessage=True,
                        errorTitle="O, X, ? 중 하나", error="정답 칸에는 O(맞음), X(틀림), ?(모름)만 넣을 수 있습니다.")
    ws.add_data_validation(dv)
    if ws.max_row >= 2:                       # 연결이 0건인 학과(C37 뒤 전공심화 보건의료정보 등)도 시트는 만든다
        dv.add(f"L2:L{ws.max_row}")

    ms = wb.create_sheet("빠진연결")
    ms.append(MISSING_COLS)
    linked = defaultdict(list)
    for l in links:
        linked[(l["dept_id"], l["cert_id"], l["subject"])].append(courses[l["course_id"]]["name"])
    # 학과가 안내하는 자격 중 시험과목이 있는 것 전부 — 우리 연결이 0건인 자격도 넣어야 재현율이 보인다
    pairs = sorted((d, cid) for d, cs in dept_certs.items() for cid in cs
                   if any(info.get(cid, {}).get(ph) for ph in ("written", "practical")))
    for d, cid in pairs:
        for ph in ("written", "practical"):
            for i, sname in enumerate(info.get(cid, {}).get(ph, []), 1):
                key = (d, cid, f"{ph}:{i}")
                ms.append([d, dept_names.get(d), certs.get(cid), phase_ko[ph], sname, ", ".join(sorted(set(linked.get(key, [])))), "",
                           cid, f"{ph}:{i}"])

    cs = wb.create_sheet("학과과목")
    cs.append(["dept_id", "학년", "학기", "과목", "course_id"])
    for c in sorted(courses.values(), key=lambda c: (c["dept_id"], c["year"] or 0, c["semester"] or 0, c["name"])):
        cs.append([c["dept_id"], c["year"], c["semester"], c["name"], c["course_id"]])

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
    verdicts, unrecognized = [], []
    for r in rows[1:]:
        if not r or not r[h.index("dept_id")]:           # 표 아래 메모 줄 등은 건너뛴다
            continue
        cell = r[h.index("정답(O/X/?)")]
        v = parse_verdict(cell)
        if v is None:
            unrecognized.append(str(cell))
            v = ""
        verdicts.append({"dept_id": r[h.index("dept_id")], "course_id": r[h.index("course_id")],
                         "cert_id": r[h.index("cert_id")], "subject": r[h.index("subject")], "verdict": v})
    mrows = list(wb["빠진연결"].iter_rows(values_only=True))
    mh = mrows[0]
    missing = [{"dept_id": r[mh.index("dept_id")], "cert_id": r[mh.index("cert_id")], "subject": r[mh.index("subject")],
                "courses": r[mh.index("추가로 도움 되는 과목(쉼표)")]} for r in mrows[1:] if r and r[mh.index("dept_id")]]
    depts = sorted({v["dept_id"] for v in verdicts} | {m["dept_id"] for m in missing})
    links, _, names, _, _, _ = _load_context(depts)
    return {**score(links, verdicts, missing, names), "unrecognized_verdicts": unrecognized}


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="pipeline.review")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--depts", nargs="+", default=["mjc-itc", "mjc-adv-itc"])   # 검토자(봉준표)가 아는 정보통신만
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
        if r["already_linked_names"]:
            print("이미 연결돼 있어 빠진 과목으로 세지 않음:", r["already_linked_names"])
        if r["unrecognized_verdicts"]:
            print("알 수 없는 정답 표기(O/X/?로 고쳐 주세요):", r["unrecognized_verdicts"])


if __name__ == "__main__":
    main()
