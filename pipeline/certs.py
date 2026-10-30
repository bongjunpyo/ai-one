"""학과 안내 자격 문자열 → cert_id 해석 (조사 문서 §5.3).

사전에 없으면 None — 지어내지 않고 "판정 불가"로 집계한다.
"""

import re
import unicodedata

from pipeline.normalize import norm, split_aliases


def build_index(entries: list[dict]) -> dict[str, str]:
    index: dict[str, str] = {}
    for e in entries:
        # 별칭만 있는 항목(name 없음)은 기존 cert_id에 별칭을 더한다
        for key in [k for k in [e.get("name"), *e.get("aliases", [])] if k]:
            k = norm(key)
            if index.get(k, e["cert_id"]) != e["cert_id"]:
                raise ValueError(f"alias collision: {key!r} → {index[k]} / {e['cert_id']}")
            index[k] = e["cert_id"]
    return index


def resolve(raw: str, index: dict[str, str]) -> str | None:
    if (hit := index.get(norm(raw))):
        return hit
    main, aliases = split_aliases(raw)
    for k in [main, *aliases]:
        if k in index:
            return index[k]
    return None


_GRADE_TAIL = re.compile(r"(산업기사|기능사|기사)$")
_NOISE = re.compile(r"\s*(국가기술\s*자격증|국가\s*자격증|자격증|자격\s*이수|자격인증서)$")
# `X국가자격증 Y` — 쉼표가 빠진 두 이름. 뒤가 등급이면 한 이름이다 (`메이크업 자격증 1급`·`Ⅰ급`·`초급`)
_SEP = re.compile(r"(?:국가기술\s*|국가\s*)?자격증\s+(?!\d|[Ⅰ-Ⅻ]|[IVX]+급|[초중고특]급)(?=\S)")
# 괄호 속 분류 꼬리표(`(국가기술자격)`·`(국가공인)`)는 분야가 아니다
_TAG = re.compile(r"(?:국가(?:기술|전문)?|민간|(?:국가)?공인(?:민간)?)(?:자격증?)?")


def _split_slash(s: str) -> list[str]:
    """괄호 밖 `/`에서만 나눈다: `컬러리스트산업기사/기사` → 둘, `소방설비기사(기계/전기)` → 하나."""
    out, depth, cur = [], 0, ""
    for ch in s:
        depth = max(depth + {"(": 1, ")": -1}.get(ch, 0), 0)
        if ch == "/" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return out + [cur]
_LEAD = re.compile(r"^국가공인\s*")


def _variants(raw: str) -> list[str]:
    """한 표기에서 나올 수 있는 자격명들: `A/B`, `컬러리스트산업기사/기사`, `전기(산업)기사`, 꼬리말 `자격증`,
    `미용사(피부)국가자격증 국가공인맞춤형화장품조제관리사`(쉼표 빠짐)."""
    parts = []
    for chunk in _SEP.split(raw):
        prev = None
        for p in (x.strip() for x in _split_slash(chunk)):
            if prev and p in ("산업기사", "기능사", "기사"):
                p = _GRADE_TAIL.sub("", prev) + p
            prev = p
            parts += [p.replace("(산업)기사", "기사"), p.replace("(산업)기사", "산업기사")] if "(산업)기사" in p else [p]
    return [_NOISE.sub("", _LEAD.sub("", p)) for p in parts if p]


def _qualifiers(v: str) -> list[str] | None:
    """`미용사(네일아트)` → [`네일아트`], `소방설비기사(기계, 전기)` → [`기계`, `전기`].
    괄호가 없거나 분류 꼬리표뿐이면 None — 분야를 밝히지 않은 이름."""
    m = re.search(r"\(([^)]*)", unicodedata.normalize("NFKC", v))
    if not m:
        return None
    qs = [norm(x) for x in re.split(r"[,、·•ㆍᆞ・/]", m.group(1))]
    return [q for q in qs if q and not _TAG.fullmatch(q)] or None


def _field_matches(q: str, field: str) -> bool:
    """괄호 분야가 사전 분야와 같은가: `전기`↔`전기분야`, `동물분야`↔`동물`, `네일아트`↔`네일` (앞부분이 같음)."""
    return field.startswith(q) or q.startswith(field)


def resolve_many(raw: str, index: dict[str, str]) -> list[str]:
    """표기 하나 → cert_id[] (결정론 규칙만). 규칙: 정확·별칭 → 등급 위치(`X 3급`↔`3급 X`) → 분야 종목(`X(기계분야)`).
    분야 종목: 분야를 밝히지 않은 이름(`소방설비기사`)은 모든 분야로, 밝힌 이름(`미용사(피부)`·`(기계, 전기)`)은
    그 분야들만 — 밝힌 분야 중 하나라도 사전에 없으면(`(풍력)`) 다른 분야로 바꾸지 않고 판정 불가."""
    hits: set[str] = set()
    if (h := resolve(raw, index)):       # 원문 그대로가 별칭이면 그것도 — 꼬리 `자격증`을 떼면 놓친다(JPT, 10-30)
        hits.add(h)
    for v in _variants(raw):
        if (h := resolve(v, index)):
            hits.add(h)
            continue
        main, _ = split_aliases(v)
        cands = [main]
        if (m := re.fullmatch(r"(.+?)(\d급)", main)):
            cands.append(m.group(2) + m.group(1))
        exact = next((index[c] for c in cands if c in index), None)
        if exact:
            hits.add(exact)
            continue
        qs = _qualifiers(v)
        for c in cands:
            fields = [(k[len(c) + 1:].split(")")[0], cid) for k, cid in index.items() if k.startswith(c + "(")]
            per = [[cid for f, cid in fields if _field_matches(q, f)] for q in qs] if qs else [[cid for _, cid in fields]]
            if fields and all(per):
                hits.update(cid for p in per for cid in p)
                break
    return sorted(hits)
