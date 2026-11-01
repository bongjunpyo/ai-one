"""자격 사다리: 같은 직무의 기능사 → 산업기사 → 기사 단계 묶기 (예: 프로그래밍기능사 → 정보처리산업기사 → 정보처리기사).

결정론 규칙: 이름에서 등급 꼬리(`산업기사`·`기능사`·`기사`)를 뗀 이름(+분야 괄호)이 같으면 같은 사다리.
이름이 바뀐 자격은 Q-Net 본문에서 확인된 옛 이름으로 잇는다 — 자기 이름으로는 단계가 하나뿐일 때만.
한 등급에 자격이 둘 이상이면 어느 것인지 알 수 없으므로 묶지 않는다. 단계가 하나뿐이면 사다리가 아니다.
"""

import re
from collections import defaultdict

GRADES = ("기능사", "산업기사", "기사")          # 낮은 단계부터
_NAME = re.compile(r"(.+?)(산업기사|기능사|기사)(\(.+\))?")


def certs_from_entries(entries: list[dict]) -> list[dict]:
    """자격 사전 항목 → build_ladders 입력. 이름 없이 별칭만 있는 항목(옛 이름)은 같은 cert_id에 합친다."""
    aliases: dict[str, list[str]] = defaultdict(list)
    for e in entries:
        aliases[e["cert_id"]] += e.get("aliases", [])
    return [{"cert_id": e["cert_id"], "name": e["name"], "grade": e.get("grade"), "aliases": aliases[e["cert_id"]]}
            for e in entries if e.get("name")]


def stem_of(name: str) -> tuple[str, str] | None:
    """`소방설비산업기사(기계분야)` → (`소방설비(기계분야)`, `산업기사`)"""
    m = _NAME.fullmatch(name.strip())
    return (m.group(1) + (m.group(3) or ""), m.group(2)) if m else None


def build_ladders(certs: list[dict]) -> dict[str, str]:
    """certs: [{cert_id, name, grade, aliases}] → {cert_id: ladder_key} (사다리에 든 자격만)."""
    own: dict[str, tuple[str, str]] = {}
    groups: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for c in certs:
        s = stem_of(c["name"])
        if s and s[1] == c.get("grade"):          # 등급 칸과 이름 꼬리가 같을 때만
            own[c["cert_id"]] = s
            groups[s[0]][s[1]].append(c["cert_id"])
    key = {cid: s[0] for cid, s in own.items()}
    for c in certs:                               # 옛 이름으로 잇기
        cid = c["cert_id"]
        if cid not in own or len(groups[own[cid][0]]) > 1:
            continue
        stem, grade = own[cid]
        for a in c.get("aliases", []):
            sa = stem_of(a)
            if sa and sa[1] == grade and sa[0] != stem and sa[0] in groups and grade not in groups[sa[0]]:
                key[cid] = sa[0]
                break
    by_key: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for cid, k in key.items():
        by_key[k][own[cid][1]].append(cid)
    return {cid: k for k, g in by_key.items() if len(g) >= 2 and all(len(v) == 1 for v in g.values())
            for v in g.values() for cid in v}


def gisa_for_advanced(cert_ids: set[str], ladders: dict[str, str], certs: list[dict]) -> set[str]:
    """C37 — 전공심화 학과(학사학위 → 기사 응시)의 안내 자격: 산업기사를 같은 사다리의 기사로 바꾼다.
    사다리에 기사가 없으면 산업기사 그대로, 기사가 이미 있으면 산업기사만 빠진다(집합이라 하나로)."""
    grade = {c["cert_id"]: c.get("grade") for c in certs}
    gisa = {k: cid for cid, k in ladders.items() if grade.get(cid) == "기사"}
    return {gisa.get(ladders.get(c, ""), c) if grade.get(c) == "산업기사" else c for c in cert_ids}


def ladder_members(ladders: dict[str, str], certs: list[dict], cert_id: str) -> list[tuple[str, str]]:
    """그 자격이 속한 사다리 → [(등급, cert_id)] 낮은 단계부터. 사다리가 없으면 []."""
    k = ladders.get(cert_id)
    grade = {c["cert_id"]: c.get("grade") for c in certs}
    return sorted(((grade[c], c) for c, kk in ladders.items() if kk == k and k), key=lambda t: GRADES.index(t[0])) if k else []
