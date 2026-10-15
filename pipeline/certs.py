"""학과 안내 자격 문자열 → cert_id 해석 (조사 문서 §5.3).

사전에 없으면 None — 지어내지 않고 "판정 불가"로 집계한다.
"""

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
