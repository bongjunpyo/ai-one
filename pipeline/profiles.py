"""학과 소개 페이지(프로필) ↔ 교육과정 dept_id 연결, 자격 문자열 해석 리포트.

연결 순서: 직접 지정(profile_overrides) → 같은 학과(일반·계약) → 전공심화는 같은 슬러그의 일반 학과.
못 찾으면 None — 화면에서 "학과 안내 자료 없음"으로 드러낸다.
"""

from collections import Counter

from pipeline.certs import resolve_many
from pipeline.sources.mjc_curricula import dept_id_for

CONTRACT_PREFIX = "F"  # 학과 페이지 코드 F계열 = 조기취업형 계약학과


def page_program(code: str) -> str:
    return "contract" if code.startswith(CONTRACT_PREFIX) else "regular"


def is_advanced(dept_id: str, school: str = "mjc") -> bool:
    """전공심화 학과(dept_id `{학교}-adv-…`, departments.program = advanced)."""
    return dept_id.startswith(f"{school}-adv-")


def is_excluded_page(page: dict, units: dict) -> bool:
    """서비스에서 뺀 프로그램(units.excluded_programs)의 학과 페이지인가. 학과 단위(excluded)는 보지 않는다 —
    한 페이지를 여러 학과가 같이 쓸 수 있어(profile_overrides) 학과 하나를 뺐다고 페이지까지 지우면 안 된다."""
    return page_program(page["code"]) in units.get("excluded_programs", [])


def link_profiles(dept_ids: list[str], profiles: list[dict], units: dict, school: str = "mjc") -> dict:
    by_name = {p["dept_name"]: p["code"] for p in profiles}
    by_dept: dict[str, str] = {}
    for p in profiles:
        dept_id, mapped = dept_id_for(school, page_program(p["code"]), p["dept_name"], units)
        if mapped:
            by_dept[dept_id] = p["code"]
    overrides = units.get("profile_overrides", {})
    links = {}
    for d in dept_ids:
        if d in overrides:
            links[d] = by_name.get(overrides[d])
        elif d in by_dept:
            links[d] = by_dept[d]
        elif is_advanced(d, school):
            links[d] = by_dept.get(d.replace("-adv-", "-", 1))
        else:
            links[d] = None
    return links


def cert_report(profiles: list[dict], index: dict[str, str]) -> dict:
    strings = Counter(s for p in profiles for s in set(p.get("certificates", [])))
    unresolved = {s: n for s, n in strings.items() if not resolve_many(s, index)}
    return {
        "unique_strings": len(strings),
        "resolved": len(strings) - len(unresolved),
        "unresolved": len(unresolved),
        "unresolved_top": [{"raw": s, "pages": n}
                           for s, n in sorted(unresolved.items(), key=lambda p: (-p[1], p[0]))[:50]],
    }


def referenced_certs(profiles: list[dict], index: dict[str, str], prefix: str = "") -> list[str]:
    """학과 페이지들이 안내하는 자격 중 사전으로 해석된 cert_id (중복 제거·정렬)."""
    ids = {c for p in profiles for s in p.get("certificates", []) for c in resolve_many(s, index)}
    return sorted(i for i in ids if i.startswith(prefix))
