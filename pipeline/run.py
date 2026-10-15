"""파이프라인 실행 진입점. 단계는 서로 독립이고 다시 실행해도 같은 결과(멱등).

    uv run python -m pipeline.run mjc-board --year-from 2024 --year-to 2026
    uv run python -m pipeline.run mjc-curricula
    uv run python -m pipeline.run depts --src ~/hackathon_mjc/data/depts
    DATA_GO_KR_KEY=... uv run python -m pipeline.run qnet-list
    DATA_GO_KR_KEY=... uv run python -m pipeline.run qnet-schedule --year 2027
"""

import argparse
import json
from pathlib import Path

from pipeline.certs import build_index
from pipeline.report import build_report
from pipeline.sources import mjc_board, qnet
from pipeline.sources.mjc_curricula import build_curriculum
from pipeline.sources.mjc_depts import convert_dept

ROOT = Path(__file__).resolve().parent.parent
PAGE = 50  # 시험일정 API numOfRows 상한(제3자 자료 기준, 실측 전)


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_cert_dict(dict_dir: Path) -> list[dict]:
    # certifications.json(수동: 어학·대한상의 등) + certifications_qnet.json(Q-Net 수집분)
    return [e for f in sorted(dict_dir.glob("certifications*.json"))
            for e in json.loads(f.read_text(encoding="utf-8"))]


def step_depts(a) -> None:
    depts = []
    for f in sorted(Path(a.src).glob("*.json")):
        src = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(src, dict) or "dept_id" not in src:
            continue
        d = convert_dept(src, a.school, a.entry_year)
        _dump(Path(a.out) / f"{d['dept_id']}.json", d)
        depts.append(d)
    report = build_report(depts, build_index(load_cert_dict(Path(a.dict))))
    _dump(Path(a.out) / "_report.json", report)
    c = report["certificates"]
    print(f"학과 {report['depts']} · 과목 {report['courses']['total']} · "
          f"자격 문자열 {c['unique_strings']}종 중 해석 {c['resolved']} / 미해석 {c['unresolved']} · "
          f"검사 이상 {sum(map(len, report['issues'].values()))}건")


def step_qnet_list(a) -> None:
    text = qnet.fetch(qnet.LIST_URL, {}, ROOT / "data/raw/qnet", "qual_list")
    certs = qnet.parse_qual_list(text)
    _dump(Path(a.dict) / "certifications_qnet.json", certs)
    print(f"Q-Net 종목 {len(certs)}개 저장")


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


def step_mjc_board(a) -> None:
    years = set(range(a.year_from, a.year_to + 1))
    m = mjc_board.crawl(Path(a.out), years, set(a.programs))
    print(f"첨부 {len(m)}개 저장 → {a.out}/manifest.json")


def step_mjc_curricula(a) -> None:
    raw, out = Path(a.raw), Path(a.out)
    units = json.loads(Path(a.units).read_text(encoding="utf-8"))
    files, skipped = [], []
    for e in json.loads((raw / "manifest.json").read_text(encoding="utf-8")):
        if not e["file"].lower().endswith(".pdf"):
            skipped.append({"file": e["file"], "reason": "not pdf"})
            continue
        cur, issues = build_curriculum("mjc", e, raw / e["file"], units)
        if not cur["courses"]:
            skipped.append({"file": e["file"], "reason": "; ".join(issues)})
            continue
        _dump(out / str(e["year"]) / e["program"] / f"{cur['dept_id']}.json", cur)
        files.append({"file": e["file"], "dept_id": cur["dept_id"], "entry_year": e["year"],
                      "program": e["program"], "courses": len(cur["courses"]),
                      "credits": sum(c["credits"] or 0 for c in cur["courses"]), "issues": issues})
    _dump(out / "_report.json", {"parsed": len(files), "skipped": skipped, "files": files})
    print(f"교육과정 {len(files)}개 변환 · 건너뜀 {len(skipped)} · "
          f"이슈 있는 파일 {sum(1 for f in files if f['issues'])}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="pipeline.run")
    sub = p.add_subparsers(dest="step", required=True)
    d = sub.add_parser("depts", help="학과·과목 변환 + 자격 문자열 해석 + _report.json")
    d.add_argument("--school", default="mjc")
    d.add_argument("--entry-year", type=int, default=2026)
    d.add_argument("--src", required=True, help="해커톤 data/depts 폴더 (읽기 전용 입력)")
    d.add_argument("--out", default=str(ROOT / "data/depts/mjc"))
    d.add_argument("--dict", default=str(ROOT / "data/dict"))
    q = sub.add_parser("qnet-list", help="Q-Net 국가자격 종목 목록 → data/dict/certifications_qnet.json")
    q.add_argument("--dict", default=str(ROOT / "data/dict"))
    s = sub.add_parser("qnet-schedule", help="Q-Net 시험일정 → data/exam/")
    s.add_argument("--year", type=int, required=True)
    s.add_argument("--qualgb", default="T", choices=["T", "C", "W", "S"])
    b = sub.add_parser("mjc-board", help="명지 교육과정 게시판 → 교과과정표 원본 + manifest")
    b.add_argument("--year-from", type=int, default=2024)
    b.add_argument("--year-to", type=int, default=2026)
    b.add_argument("--programs", nargs="+", default=["regular", "advanced", "contract"])
    b.add_argument("--out", default=str(ROOT / "data/raw/mjc/curricula"))
    c = sub.add_parser("mjc-curricula", help="교과과정표 PDF → data/curricula/mjc/{입학년도}/{과정}/")
    c.add_argument("--raw", default=str(ROOT / "data/raw/mjc/curricula"))
    c.add_argument("--units", default=str(ROOT / "data/schools/mjc_units.json"))
    c.add_argument("--out", default=str(ROOT / "data/curricula/mjc"))
    a = p.parse_args(argv)
    {"mjc-board": step_mjc_board, "mjc-curricula": step_mjc_curricula, "depts": step_depts, "qnet-list": step_qnet_list, "qnet-schedule": step_qnet_schedule}[a.step](a)


if __name__ == "__main__":
    main()
