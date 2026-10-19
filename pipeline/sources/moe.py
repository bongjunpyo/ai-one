"""교육부 「학교별 교육편제단위의 교육과정_전문대학」(data.go.kr 15152063, 반기) → 과목 설명(교과목해설).

파일은 공공데이터포털에서 사람이 내려받는다(캡차). 명지 행만 골라 우리 course_id에 붙인다.
학기 배치는 이 데이터에 없으므로 쓰지 않는다 — 과목 설명만 매칭 근거로 쓴다.
"""

import re

from pipeline.ids import course_slug
from pipeline.sources.mjc_curricula import dept_id_for

PROGRAM = {"일반과정": "regular", "학사학위전공심화(경력없음)": "advanced", "학사학위전공심화(경력있음)": "advanced",
           "계약학과": "contract"}


def match_moe(rows: list[dict], units: dict, courses_by_dept: dict, school_name: str = "명지전문대학",
              school: str = "mjc") -> tuple[dict, dict]:
    """rows: XLSX 행(dict), courses_by_dept: {dept_id: {course_id}} → ({course_id: {description, ...}}, 리포트)"""
    out: dict[str, dict] = {}
    rep = {"rows": 0, "matched": 0, "no_description": 0, "course_not_found": 0, "unit_not_found": []}
    for r in rows:
        if r["학교명"] != school_name or r["학부특성명"] not in PROGRAM:
            continue
        rep["rows"] += 1
        unit = re.sub(r"\(\d년제\)$", "", r["학부·과(전공)명"]).strip()
        dept_id, mapped = dept_id_for(school, PROGRAM[r["학부특성명"]], unit, units)
        if not mapped:
            if unit not in rep["unit_not_found"]:
                rep["unit_not_found"].append(unit)
            continue
        desc = (r.get("교과목해설") or "").strip()
        if not desc:
            rep["no_description"] += 1
            continue
        cid = f"{dept_id}-{course_slug(r['교육과정'])}"
        if cid not in courses_by_dept.get(dept_id, set()):
            rep["course_not_found"] += 1
            continue
        out[cid] = {"description": desc, "moe_credits": r.get("학점"), "moe_category": r.get("이수구분")}
        rep["matched"] += 1
    return out, rep
