"""과목 ↔ 시험과목 연결 (조사 문서 §5.3·§6, design-4 4.1을 시험과목 단위로).

결정론 규칙만 쓴다(AI 없음). 결과는 모두 '추정'(estimated) — 사람이 하나하나 확인한 연결만 confirmed가 된다.
  1. 수동 키워드 사전(data/dict/subject_keywords.json)이 있는 시험과목: core 일치 → 핵심, support 일치 → 보조
  2. 사전이 없는 시험과목: 시험과목명의 핵심어(일반어·두 글자 일반어 제외)가 과목명에 들어 있으면 → 보조
  - 그 자격증을 안내하는 학과의 과목만 연결한다(다른 학과 과목에 같은 단어가 있어도 연결하지 않음)
  - exclude 단어가 과목명에 있으면 연결하지 않는다
  3. 출제기준(Q-Net)·수동 출제항목 용어: 3글자 이상만. 넓은 말(CRIT_BROAD)은 교차 확인에만 쓴다
"""

import re

from pipeline.normalize import norm

# 시험과목명에 흔하지만 그것만으로는 과목을 특정하지 못하는 말
GENERIC = {"활용", "일반", "실무", "기초", "기본", "이론", "개론", "관리", "기술", "기반", "구현", "응용", "작업",
           "운용", "실습", "및", "등", "작성", "제작", "분석", "설계", "계획", "평가", "운영", "법규", "안전관리",
           "개요", "원리", "실기", "필기", "과목", "전략"}
# 두 글자 일반어: 낱말 경계를 넘어 우연히 걸린다(`승강기구조` ⊃ `기구`). 자동 핵심어로는 쓰지 않고, 이 말이 핵심인
# 시험과목은 수동 키워드 사전으로 잇는다 (사용자 확정 2026-10-19 — 기존 두 글자 자동 연결 113건 중 9개 말 54건 차단)
GENERIC_SHORT = {"설비", "기구", "장치", "전기", "기계", "안전", "시험", "재료", "정비"}
MAX_COURSES = 8  # 시험과목 하나에 이보다 많이 걸리면 키워드가 넓다는 신호 (리포트에만 표시)
CRIT_MIN = 3     # 출제항목 용어 최소 길이: 두 글자는 다른 단어 속에서 우연히 걸린다 (`로그` ⊂ `프로그래밍`)
# 홀로는 과목을 특정하지 못하는 말: 새 연결의 근거로는 안 쓰고, 이미 있는 키워드 연결의 교차 확인에만 쓴다
CRIT_BROAD = {"인터넷", "네트워크", "시스템", "소프트웨어", "관리", "안전관리"}


def subject_tokens(name: str) -> list[str]:
    parts = [re.sub(r"(?<=[가-힣])의$", "", p) for p in re.split(r"[\s,·/()]+|및", name)]  # `피부의` → `피부`
    return [norm(p) for p in parts if len(p) >= 2 and p not in GENERIC and p not in GENERIC_SHORT]


def _hits(course_norm: str, words: list[str]) -> list[str]:
    return [w for w in words if norm(w) and norm(w) in course_norm]


def build_links(courses_by_dept: dict, dept_certs: dict, subjects_by_cert: dict, manual: dict) -> list[dict]:
    """courses_by_dept: {dept_id: [{course_id, name}]}, dept_certs: {dept_id: {cert_id}},
    subjects_by_cert: {cert_id: [{phase, ord, name}]}, manual: {cert_id: {"phase:시험과목명": {core, support, exclude}}}"""
    out, seen = [], set()
    for dept_id, certs in sorted(dept_certs.items()):
        for co in courses_by_dept.get(dept_id, []):
            cn = norm(co["name"])
            for cert_id in sorted(certs):
                for s in subjects_by_cert.get(cert_id, []):
                    rule = manual.get(cert_id, {}).get(f"{s['phase']}:{s['name']}")
                    if rule and _hits(cn, rule.get("exclude", [])):
                        continue
                    words = (rule.get("core", []) + rule.get("support", [])) if rule else subject_tokens(s["name"])
                    if rule:
                        core, sup = _hits(cn, rule.get("core", [])), _hits(cn, rule.get("support", []))
                        strength, matched, basis = ("core", core, "keyword_manual") if core else \
                            ("support", sup, "keyword_manual")
                    else:
                        strength, matched, basis = "support", _hits(cn, subject_tokens(s["name"])), "keyword_auto"
                    if not matched and co.get("description"):
                        # 과목명엔 없고 과목 설명(교육부 교과목해설)에만 있으면 보조, 근거 종류를 따로 표시
                        # 설명은 길어서 짧은 말이 우연히 걸린다 → 자동 핵심어는 3글자 이상만
                        dwords = words if rule else [w for w in words if len(w) >= 3]
                        strength, matched = "support", _hits(norm(co["description"]), dwords)
                        basis = f"{'keyword_manual' if rule else 'keyword_auto'}_description"
                    # 출제기준·수동 출제항목 용어: 키워드 연결이 있으면 교차 확인 근거, 없으면 단독 근거(보조)
                    terms = [t for t in s.get("terms", []) if len(t) >= CRIT_MIN]
                    crit = _hits(cn, terms)
                    own = [t for t in terms if t not in CRIT_BROAD]      # 홀로 연결을 만들 수 있는 용어
                    # 통합 필기(기능사 `A,B`)의 용어는 어느 시험과목 내용인지 알 수 없다 → 교차 확인에만 쓴다
                    if not matched and own and not s.get("combined"):
                        if name_hits := _hits(cn, own):
                            strength, matched, basis = "support", name_hits, "criteria_term"
                        elif co.get("description"):
                            strength, matched = "support", _hits(norm(co["description"]), own)
                            basis = "criteria_term_description"
                    key = (co["course_id"], cert_id, s["phase"], s["ord"])
                    if matched and key not in seen:
                        seen.add(key)
                        out.append({"course_id": co["course_id"], "cert_id": cert_id,
                                    "subject": f"{s['phase']}:{s['ord']}", "subject_name": s["name"],
                                    "strength": strength, "basis": basis, "confidence": "estimated",
                                    "matched": matched, "dept_id": dept_id,
                                    **({"criteria_matched": crit} if crit and basis.startswith("keyword") else {})})
    return out


def link_report(links: list[dict], dept_certs: dict, subjects_by_cert: dict) -> dict:
    """학과·자격증별: 시험과목 중 연결 과목이 1개 이상인 비율, 과매칭 시험과목."""
    from collections import defaultdict
    by = defaultdict(set)
    per_subject = defaultdict(set)
    for l in links:
        by[(l["dept_id"], l["cert_id"])].add(l["subject"])
        per_subject[(l["dept_id"], l["cert_id"], l["subject"])].add(l["course_id"])
    rows = []
    for dept_id, certs in sorted(dept_certs.items()):
        for cert_id in sorted(certs):
            total = len(subjects_by_cert.get(cert_id, []))
            if total:
                rows.append({"dept_id": dept_id, "cert_id": cert_id, "subjects": total,
                             "covered": len(by[(dept_id, cert_id)])})
    over = [{"dept_id": d, "cert_id": c, "subject": s, "courses": len(v)}
            for (d, c, s), v in per_subject.items() if len(v) > MAX_COURSES]
    covered = sum(1 for r in rows if r["covered"])
    return {"pairs": len(rows), "pairs_with_any_link": covered, "links": len(links),
            "core_links": sum(1 for l in links if l["strength"] == "core"), "overmatched_subjects": over,
            "by_pair": rows}


def drop_overbroad(links: list[dict]) -> tuple[list[dict], list[dict]]:
    """자동 연결 중 한 학과에서 MAX_COURSES개를 넘게 잡힌 시험과목은 정보가 없으므로 뺀다(수동 사전 필요로 보고)."""
    from collections import defaultdict
    groups = defaultdict(list)
    for l in links:
        if l["basis"].startswith(("keyword_auto", "criteria_term")):
            groups[(l["dept_id"], l["cert_id"], l["subject"])].append(l)
    broad = {k for k, v in groups.items() if len(v) > MAX_COURSES}
    kept = [l for l in links if not (l["basis"].startswith(("keyword_auto", "criteria_term")) and (l["dept_id"], l["cert_id"], l["subject"]) in broad)]
    dropped = [{"dept_id": d, "cert_id": c, "subject": s, "courses": len(groups[(d, c, s)])} for d, c, s in sorted(broad)]
    return kept, dropped
