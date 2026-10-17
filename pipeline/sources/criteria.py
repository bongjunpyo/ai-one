"""Q-Net 출제기준(Crownix 뷰어에서 PDF로 저장) → 시험과목 > 주요항목 > 세부항목 > 세세항목.

PDF 표 규칙 (정보처리산업기사 2025~2027로 확인)
  필기: [필기과목명, 문제수, 주요항목, 세부항목, 세세항목]  실기: [실기과목명, 주요항목, 세부항목, 세세항목]
  - 병합 셀은 None → 위 행 값을 이어받는다
  - 셀 안 줄바꿈은 칸 너비 때문이라 붙여 쓴다 (`활\\n용` → `활용`)
  - 세세항목이 번호 없이 시작하면 앞 항목이 페이지에서 잘린 것 → 이어 붙인다
"""

import re

_NUM = re.compile(r"^\s*\d+\.\s*")


def _cell(v) -> str:
    return "".join((v or "").split("\n")).strip()


def _strip(s: str) -> str:
    return _NUM.sub("", s).strip()


def parse_criteria(path) -> dict:
    import pdfplumber

    meta, phases = {}, {"written": [], "practical": []}
    carry: dict[str, list[str | None]] = {"written": [None] * 4, "practical": [None] * 4}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                head = [c for c in (table[0] or []) if c]
                if head and head[0] == "직무분야" and not meta:
                    row = table[0]
                    meta["name"] = _cell(row[row.index("자격종목") + 1])
                    period = _cell(row[row.index("적용기간") + 2] or row[row.index("적용기간") + 1])
                    meta["period"] = [d.replace(".", "-") for d in re.findall(r"\d{4}\.\d{2}\.\d{2}", period)]
                    continue
                if not head or head[0] not in ("필기과목명", "실기과목명"):
                    continue
                phase = "written" if head[0] == "필기과목명" else "practical"
                cols = (0, 2, 3, 4) if phase == "written" else (0, 1, 2, 3)
                for row in table[1:]:
                    vals = [_cell(row[i]) if i < len(row) else "" for i in cols]
                    if not any(vals):
                        continue
                    cur = carry[phase]
                    for i, v in enumerate(vals[:3]):
                        if v:
                            cur[i] = v
                    sub = vals[3]
                    subjects = phases[phase]
                    if not subjects or subjects[-1]["name"] != cur[0]:
                        subjects.append({"name": cur[0], "items": []})
                    items = subjects[-1]["items"]
                    # 번호 없이 시작하는 세세항목 + 같은 세부항목 = 앞 페이지에서 잘린 문장 (페이지 첫 행은 상위 칸을 다시 적는다)
                    if sub and not _NUM.match(sub) and items and items[-1]["detail"] == _strip(cur[2] or ""):
                        items[-1]["subdetail"] += sub
                        continue
                    if sub or vals[2]:
                        items.append({"major": _strip(cur[1] or ""), "detail": _strip(cur[2] or ""),
                                      "subdetail": _strip(sub)})
    return {**meta, **phases}


# 출제기준 항목에 흔하지만 내용을 특정하지 못하는 말 (항목 하나 = 용어 하나로 만들 때 뺀다)
CRIT_GENERIC = {"기초", "활용", "종류", "특징", "개념", "및", "이해", "기본", "작성", "작성하기", "하기", "구성", "방법",
                "원리", "응용", "관리", "설치", "운영", "기법", "분석", "설계", "구현", "적용", "등", "일반", "실무",
                "모델링"}  # 모델링: 3D·소프트웨어 등 분야마다 뜻이 달라 근거가 못 된다


def _phrase_term(phrase: str) -> str:
    words = [w for w in re.split(r"\s+", _strip(phrase)) if w and w not in CRIT_GENERIC]
    words = [re.sub(r"하기$", "", w) for w in words]
    from pipeline.normalize import norm
    return norm("".join(words))


def criteria_terms(items: list[dict], practical: bool = False) -> list[str]:
    """항목(세부항목·세세항목) 하나를 용어 하나로: 일반어를 뺀 나머지. 실기 세세항목은 문장이라 세부항목만 쓴다."""
    fields = ("detail",) if practical else ("detail", "subdetail")
    terms = {_phrase_term(i[f]) for i in items for f in fields if i.get(f)}
    return sorted(t for t in terms if len(t) >= 2)


def split_group(name: str) -> list[str]:
    """기능사 통합 필기 `A,B` · `A|B` → [A, B]"""
    return [p.strip() for p in re.split(r"[,|]", name) if p.strip()]


def current_version(versions: list[dict], today: str) -> dict | None:
    """오늘 적용 중인 출제기준. 없으면 가장 이른 미래 버전, 그것도 없으면 가장 최근 버전."""
    on = [v for v in versions if v["period"][0] <= today <= v["period"][1]]
    if on:
        return on[0]
    future = sorted((v for v in versions if v["period"][0] > today), key=lambda v: v["period"][0])
    return future[0] if future else (max(versions, key=lambda v: v["period"][1]) if versions else None)


def same_subject(a: str, b: str) -> bool:
    """시험과목 이름이 같은가: norm이 같거나, 6글자 이상·같은 길이에 한 글자만 다르면(원문 오타) 같다.
    예) Q-Net 취득방법 `컴퓨터그래픽윤용 실무` ↔ 출제기준 `컴퓨터그래픽운용 실무`. 짧은 이름은 정확히 같아야 한다."""
    from pipeline.normalize import norm

    x, y = norm(a), norm(b)
    return x == y or (len(x) == len(y) >= 6 and sum(p != q for p, q in zip(x, y)) == 1)


def attach_terms(subjects: list[dict], version: dict) -> list[dict]:
    """시험과목(Q-Net 취득방법) ← 출제기준 용어. 통합 필기(`A,B`)는 구성 시험과목 모두에 붙이고 combined로 표시."""
    out = []
    for s in subjects:
        terms, combined = [], False
        for group in version.get(s["phase"], []):
            names = split_group(group["name"])
            if any(same_subject(s["name"], n) for n in names):
                terms += criteria_terms(group["items"], practical=s["phase"] == "practical")
                combined = combined or len(names) > 1
        out.append({**s, "terms": sorted(set(terms)), "combined": combined})
    return out


def unmatched_groups(subjects: list[dict], version: dict) -> list[tuple[str, str]]:
    """어느 시험과목에도 붙지 못한 출제기준 과목 묶음 → 리포트 (조용히 버리지 않는다)."""
    return [(ph, g["name"]) for ph in ("written", "practical") for g in version.get(ph, [])
            if not any(same_subject(s["name"], n) for s in subjects if s["phase"] == ph for n in split_group(g["name"]))]
