"""_report.json — 파이프라인 품질 숫자 (조사 문서 §5.4, design-5 M9의 원자료)."""

from collections import Counter

from pipeline.certs import resolve
from pipeline.sources.mjc_depts import validate_dept


def build_report(depts: list[dict], index: dict[str, str]) -> dict:
    cats = Counter(c["category"] for d in depts for c in d["courses"])
    strings = Counter(s for d in depts for s in set(d.get("certificates", [])))
    unresolved = {s: n for s, n in strings.items() if resolve(s, index) is None}
    issues = {d["dept_id"]: i for d in depts if (i := validate_dept(d))}
    return {
        "depts": len(depts),
        "courses": {"total": sum(cats.values()), "by_category": dict(cats)},
        "certificates": {
            "unique_strings": len(strings),
            "resolved": len(strings) - len(unresolved),
            "unresolved": len(unresolved),
            # 사전 정비 우선순위: 여러 학과가 안내하는 문자열부터
            "unresolved_top": [
                {"raw": s, "depts": n}
                for s, n in sorted(unresolved.items(), key=lambda p: (-p[1], p[0]))[:50]
            ],
        },
        "issues": issues,
    }
