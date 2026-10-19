"""임베딩 실험 (bge-m3, 로컬 실행 → 크레딧 0): 과목 ↔ 시험과목 의미 유사도로 빠진 연결 후보를 찾는다.

    ~/venv/bin/python -m pipeline.embed            # 호스트(Apple MPS). Docker 이미지엔 torch를 넣지 않았다(실험 단계)

- 과목: `이름: 교육부 교과목해설`  /  시험과목: `자격명 시험과목명: 출제기준 주요·세부항목`
- 후보 범위는 links 단계와 같다 — 그 자격을 안내하는 학과의 과목만
- 평가: 기존 규칙 연결이 유사도 상위 k 안에 드는 비율(일치도) + 규칙이 못 잡은 상위 k 후보 목록(사람 검토용)
- 후보는 원래 유사도가 아니라 학과 안 상대 점수(z)로 고른다 — 같은 분야 과목은 모두 0.5 안팎이라 원 점수로는 구분이 안 된다
- 벡터는 data/embeddings/(git 제외)에 캐시, 결과만 data/eval/에 남긴다. 연결 자체는 바꾸지 않는다.
"""

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np

from pipeline.normalize import norm
from pipeline.sources.criteria import split_group

ROOT = Path(__file__).resolve().parent.parent
MODEL = "BAAI/bge-m3"


def course_text(co: dict) -> str:
    return f"{co['name']}: {co['description']}" if co.get("description") else co["name"]


def subject_text(cert_name: str, s: dict, groups: list[dict]) -> str:
    """groups: 출제기준 현재 버전의 해당 phase 과목 묶음. 이름이 맞는 묶음의 주요·세부항목만 (중복 제거, 순서 유지)."""
    terms: list[str] = []
    for g in groups:
        if norm(s["name"]) in {norm(n) for n in split_group(g["name"])}:
            for i in g["items"]:
                for t in (i["major"], i["detail"]):
                    if t and t not in terms:
                        terms.append(t)
    head = f"{cert_name} {s['name']}"
    return f"{head}: {', '.join(terms)}" if terms else head


def evaluate(courses_by_dept: dict, cvec: dict, svec: dict, dept_certs: dict, subjects: dict, links: list[dict],
             top_k: int = 5, min_z: float = 2.5) -> dict:
    """courses_by_dept: {dept: [course_id]}, cvec/svec: 정규화 벡터 → 일치도 + 후보"""
    linked = {(l["dept_id"], l["cert_id"], l["subject"], l["course_id"]) for l in links}
    hit = total = 0
    cands = []
    for dept, certs in sorted(dept_certs.items()):
        ids = courses_by_dept.get(dept, [])
        if not ids:
            continue
        mat = np.stack([cvec[c] for c in ids])
        for cert in sorted(certs):
            for s in subjects.get(cert, []):
                key = f"{s['phase']}:{s['ord']}"
                if (cert, key) not in svec:
                    continue
                sims = mat @ svec[(cert, key)]
                z = (sims - sims.mean()) / (sims.std() + 1e-6)
                order = np.argsort(-sims)
                top = {ids[i] for i in order[:top_k]}
                for c in ids:
                    if (dept, cert, key, c) in linked:
                        total += 1
                        hit += c in top
                for rank, i in enumerate(order[:top_k], 1):
                    if (dept, cert, key, ids[i]) not in linked and z[i] >= min_z:
                        cands.append({"dept_id": dept, "cert_id": cert, "subject": key, "subject_name": s["name"],
                                      "course_id": ids[i], "rank": rank, "sim": round(float(sims[i]), 4),
                                      "z": round(float(z[i]), 2)})
    return {"top_k": top_k, "min_z": min_z, "linked_total": total, "linked_in_top_k": hit,
            "agreement": round(hit / total, 3) if total else None, "candidates": cands}


def _encode(texts: dict, cache: Path, model) -> dict:
    """texts: {key: 문장} → {key: 정규화 벡터}. 같은 문장은 캐시에서 재사용."""
    store = dict(np.load(cache, allow_pickle=False)) if cache.exists() else {}
    todo = sorted({t for t in texts.values() if t not in store})
    if todo:
        vecs = model.encode(todo, batch_size=32, normalize_embeddings=True, show_progress_bar=True)
        store.update(dict(zip(todo, vecs.astype(np.float32))))
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez(cache, **store)
    return {k: store[t] for k, t in texts.items()}


def main(argv=None) -> None:
    from types import SimpleNamespace

    from pipeline.run import link_inputs
    p = argparse.ArgumentParser(prog="pipeline.embed")
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--min-z", type=float, default=2.5)
    p.add_argument("--depts", nargs="*", help="결과를 이 학과로 한정 (기본: 전체)")
    p.add_argument("--out", default=str(ROOT / f"data/eval/embed_{date.today()}.json"))
    a = p.parse_args(argv)

    d = ROOT / "data"
    inp = link_inputs(SimpleNamespace(dict=str(d / "dict"), descriptions=str(d / "descriptions"),
                                      curricula=str(d / "curricula/mjc"), depts=str(d / "depts/mjc"),
                                      exam=str(d / "exam"), today=None))
    courses, dept_certs, subjects, groups = inp["courses"], inp["dept_certs"], inp["subjects"], inp["criteria"]
    if a.depts:
        dept_certs = {k: v for k, v in dept_certs.items() if k in a.depts}
    names = {c["cert_id"]: c["name"] for f in (d / "dict").glob("certifications*.json")
             for c in json.loads(f.read_text(encoding="utf-8")) if c.get("name")}

    ctexts = {cid: course_text(co) for dept in dept_certs for cid, co in courses.get(dept, {}).items()}
    stexts = {(cid, f"{s['phase']}:{s['ord']}"): subject_text(names.get(cid, cid), s, groups.get(cid, {}).get(s["phase"], []))
              for certs in dept_certs.values() for cid in certs for s in subjects.get(cid, [])}

    import torch
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(MODEL, device="mps" if torch.backends.mps.is_available() else "cpu")
    model.max_seq_length = 512
    cache = d / "embeddings" / "bge-m3.npz"
    cvec = _encode(ctexts, cache, model)
    sk = {f"{c}|{k}": t for (c, k), t in stexts.items()}
    svec = {tuple(k.split("|")): v for k, v in _encode(sk, cache, model).items()}

    links = json.loads((d / "links" / "mjc_course_subject_links.json").read_text(encoding="utf-8"))
    r = evaluate({dept: sorted(courses.get(dept, {})) for dept in dept_certs}, cvec, svec, dept_certs, subjects,
                 [l for l in links if l["dept_id"] in dept_certs], a.top_k, a.min_z)
    flat = {cid: co for v in courses.values() for cid, co in v.items()}
    for c in r["candidates"]:
        c["course_name"], c["cert_name"] = flat[c["course_id"]]["name"], names.get(c["cert_id"])
    r["model"], r["courses"], r["subjects"] = MODEL, len(ctexts), len(stexts)
    Path(a.out).write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"과목 {len(ctexts)} · 시험과목 {len(stexts)} · 기존 연결 {r['linked_total']} 중 상위 {a.top_k} 안 "
          f"{r['linked_in_top_k']} ({r['agreement']}) · 새 후보 {len(r['candidates'])} → {a.out}")


if __name__ == "__main__":
    main()
