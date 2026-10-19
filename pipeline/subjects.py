"""시험과목 목록: Q-Net 자격정보(qnet_info.json) + Q-Net 밖 자격 수동 입력(manual_subjects.json).

manual_subjects는 공식 사이트 원문을 사람이 옮긴 것 — 출처 URL을 source로 남기고, items(출제기준 항목)를 연결 근거 용어로 쓴다.
"""

import json
from pathlib import Path

from pipeline.sources.criteria import _phrase_term

PHASES = ("written", "practical")
_SKIP = {"기타"}   # 길이·넓은 말 기준은 links.CRIT_MIN·CRIT_BROAD 한 곳에서 (Q-Net 출제기준 용어와 같은 규칙)


def exam_subjects(info: dict, manual: dict) -> dict:
    """{cert_id: {"written": [이름], "practical": [이름], "source": 출처}}"""
    out = {cid: {**{ph: v["subjects"][ph] for ph in PHASES}, "source": "qnet_info:취득방법"} for cid, v in info.items()}
    for cid, v in manual.items():
        if not cid.startswith("_"):
            out[cid] = {**{ph: [s["name"] for s in v.get(ph, [])] for ph in PHASES},
                        "source": f"manual:{v['source']['url']}"}
    return out


def manual_terms(manual: dict) -> dict:
    """{(cert_id, phase, 순번): [용어]} — 출제기준 용어와 같은 규칙(일반어 제외, norm)"""
    out = {}
    for cid, v in manual.items():
        if cid.startswith("_"):
            continue
        for ph in PHASES:
            for i, s in enumerate(v.get(ph, []), 1):
                terms = [_phrase_term(x) for x in s.get("items", []) if x not in _SKIP]
                out[(cid, ph, i)] = [t for t in dict.fromkeys(terms) if len(t) >= 2]
    return out


def load(exam_dir: Path) -> tuple[dict, dict]:
    """→ (exam_subjects, manual 원본)"""
    info_f, man_f = exam_dir / "qnet_info.json", exam_dir / "manual_subjects.json"
    info = json.loads(info_f.read_text(encoding="utf-8")) if info_f.exists() else {}
    manual = json.loads(man_f.read_text(encoding="utf-8")) if man_f.exists() else {}
    return exam_subjects(info, manual), manual
