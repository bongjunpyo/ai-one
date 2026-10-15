"""명지 어댑터 — 해커톤 산출 학과 JSON을 공통 스키마로 옮긴다 (결정 14, design-2 2.1).

입력: hackathon_mjc `data/depts/*.json` (읽기만, 코드는 가져오지 않는다)
출력: `data/depts/mjc/{dept_id}.json` — dept_id·course_id에 school_id 접두사, 정규화 이름 추가
"""

import copy

from pipeline.normalize import norm


def convert_dept(src: dict, school_id: str, entry_year: int) -> dict:
    d = copy.deepcopy(src)
    d["dept_id"] = f"{school_id}-{src['dept_id']}"
    d["school_id"] = school_id
    d["curriculum_entry_year"] = entry_year  # 이 교육과정표가 적용되는 입학년도
    for c in d["courses"]:
        c["course_id"] = f"{school_id}-{c['course_id']}"
        c["name_norm"] = norm(c["name"])
    return d


def validate_dept(d: dict) -> list[str]:
    issues, seen = [], set()
    for c in d["courses"]:
        cid = c["course_id"]
        if cid in seen:
            issues.append(f"duplicate course_id: {cid}")
        seen.add(cid)
        if not cid.startswith(d["dept_id"] + "-"):
            issues.append(f"prefix mismatch: {cid}")
        if c["semester"] not in (1, 2):
            issues.append(f"semester out of range: {cid} ({c['semester']})")
        if not 1 <= c["year"] <= d["years"]:
            issues.append(f"year out of range: {cid} ({c['year']})")
        if c["credits"] <= 0:
            issues.append(f"credits not positive: {cid}")
    return issues
