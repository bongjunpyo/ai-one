"""Q-Net 시험일정 행 → 회차.

Q-Net 시험일정 API는 한 회차를 두 행으로 준다 — 필기 접수기간만 다르고 나머지는 같다.
2026년 종목별 일정 254쌍 모두 두 번째 접수가 이틀짜리이고 필기시험 5일 전에 끝난다(빈자리 추가접수로 본다).
API에 구분 필드는 없다. 앱에 같은 회차가 두 번 보이지 않도록 한 회차로 합치고 늦은 접수를 written_reg_extra로 둔다.
"""

import hashlib
import json


def merge_extra_registration(rows: list[dict]) -> list[dict]:
    """필기 접수기간만 다른 두 행 → 한 회차(이른 접수 = written_reg, 늦은 접수 = written_reg_extra).
    셋 이상이거나, 늦은 접수가 필기시험 시작 전에 끝나지 않거나, 두 접수가 겹치면 합치지 않는다."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(json.dumps({k: v for k, v in r.items() if k != "written_reg"}, sort_keys=True,
                                     ensure_ascii=False), []).append(r)
    out = []
    for rs in groups.values():
        regs = sorted((r["written_reg"] for r in rs if r.get("written_reg")), key=lambda x: x[0])
        exam = rs[0].get("written_exam")
        if len(rs) == 2 and len(regs) == 2 and exam and regs[0][1] < regs[1][0] and regs[1][1] < exam[0]:
            out.append({**rs[0], "written_reg": regs[0], "written_reg_extra": regs[1]})
        else:
            out.extend({**r, "written_reg_extra": None} for r in rs)
    return out


def round_key(cert_id: str | None, r: dict) -> str:
    """적재 자연키. 종목 회차는 정체성(종목·구분·연도·회차·설명)으로 → 날짜가 정정돼도 같은 행(round_id) 유지.
    등급 단위 행(cert_id 없음)은 같은 회차·설명에 서로 다른 시험이 여러 행이라 내용 전체로 만든다."""
    ident = ([cert_id, r.get("qualgb"), r["impl_year"], r["impl_seq"], r.get("description")] if cert_id
             else [None, r])
    return hashlib.sha256(json.dumps(ident, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:40]
