"""NCS 공식 연계 → 과목↔시험과목 연결의 교차 확인 근거 (연결을 새로 만들지는 않는다).

자료 (공공데이터포털 파일데이터, CP949 CSV, 사람이 내려받아 data/raw/ncs/에 둔다)
  15157045 한국산업인력공단 NCS능력단위별 자격종목조회  능력단위코드 → 자격종목 (과정평가형 220종목만)
  15153998 한기대 NCS 분류                              분류코드 → 명칭 (08 문화·예술·디자인 대분류는 빠져 있다)
능력단위코드 앞 8자리 = 세분류 코드.

근거 두 가지
  units     NCS 능력단위명(일반어 제외)이 과목명에 들어 있다 → 그 자격의 공식 능력단위를 다루는 과목
  subclass  과목의 인재양성유형 → 세분류(수동 사전 data/dict/talent_ncs.json) 가 그 자격의 능력단위 세분류와 겹친다
"""

import csv
import re
from collections import defaultdict

from pipeline.normalize import norm
from pipeline.sources.criteria import CRIT_GENERIC

MIN_TERM = 3       # 과목명 일치 최소 길이 (`조색` 같은 두 글자는 우연히 걸린다)
MIN_DESC_TERM = 4  # 과목 설명은 길어서 더 길게


def read_csv(path) -> list[dict]:
    with open(path, encoding="cp949", newline="") as f:
        return list(csv.DictReader(f))


def read_classes(path) -> dict[str, str]:
    return {r["국가직무능력표준(NCS)분류"]: r["국가직무능력표준(NCS)명칭"] for r in read_csv(path)}


def build_cert_units(rows: list[dict], classes: dict, resolve) -> tuple[dict, dict]:
    """rows: 15157045 행, resolve: 자격종목명 → [cert_id] → ({cert_id: [능력단위…]}, 리포트)"""
    units: dict[str, dict[str, dict]] = defaultdict(dict)
    unresolved = set()
    for r in rows:
        cids = resolve(r["자격종목명"])
        if not cids:
            unresolved.add(r["자격종목명"])
            continue
        sub = r["능력단위코드"][:8]
        for cid in cids:
            units[cid][r["능력단위코드"]] = {"code": r["능력단위코드"], "name": r["능력단위명"],
                                          "type": r["능력단위유형명"], "subclass": sub,
                                          "subclass_name": classes.get(sub)}
    out = {cid: sorted(v.values(), key=lambda u: (u["name"], u["code"])) for cid, v in sorted(units.items())}
    return out, {"certs": len(out), "units": sum(map(len, out.values())), "unresolved_certs": sorted(unresolved)}


def unit_term(name: str) -> str:
    return norm("".join(w for w in name.split() if w not in CRIT_GENERIC))


def talent_subclasses(talent: str | None, table: dict) -> list[str]:
    """`공간디자이너, 제품디자이너` → 두 유형의 세분류 합집합. 사전 키도 norm으로 비교한다."""
    t = {norm(k): v for k, v in table.items() if not k.startswith("_")}
    whole = t.get(norm(talent or ""))
    parts = [whole] if whole else [t.get(norm(p)) for p in re.split(r"[,/]", talent or "")]
    return sorted({c for p in parts if p for c in p})


def ncs_evidence(course: dict, units: list[dict], table: dict) -> dict:
    cn, desc = norm(course["name"]), norm(course.get("description") or "")
    names = [u["name"] for u in units if len(t := unit_term(u["name"])) >= MIN_TERM and t in cn]
    dnames = [u["name"] for u in units if len(t := unit_term(u["name"])) >= MIN_DESC_TERM and desc and t in desc
              and u["name"] not in names]
    mine = talent_subclasses(course.get("talent_type"), table)
    return {"units": sorted(set(names)), "units_description": sorted(set(dnames)), "talent_mapped": bool(mine),
            "subclass": sorted(set(mine) & {u["subclass"] for u in units})}


def annotate_links(links: list[dict], courses: dict, cert_units: dict, table: dict) -> list[dict]:
    """과정평가형 대상 자격의 연결에만 `ncs` 근거를 붙인다."""
    return [{**l, "ncs": ncs_evidence(courses[l["course_id"]], cert_units[l["cert_id"]], table)}
            if l["cert_id"] in cert_units else l for l in links]


def ncs_report(links: list[dict]) -> dict:
    ev = [l["ncs"] for l in links if "ncs" in l]
    return {"links": len(links), "ncs_target": len(ev), "unit_match": sum(1 for e in ev if e["units"]),
            "unit_match_description": sum(1 for e in ev if not e["units"] and e["units_description"]),
            "talent_mapped": sum(1 for e in ev if e["talent_mapped"]),
            "subclass_agree": sum(1 for e in ev if e["subclass"]),
            "subclass_disagree": sum(1 for e in ev if e["talent_mapped"] and not e["subclass"])}
