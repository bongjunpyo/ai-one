"""Q-Net 「응시자격별 안내」(www.q-net.or.kr/crf006.do?id=crf00603) → 등급별 응시 경로·용어 정의.

페이지는 화면에서 스크립트로 채워져 원문 HTML에는 본문이 없다 → 브라우저에 표시된 본문 텍스트를 등급별로 저장해 두고
(data/raw/qnet/eligibility/elig_{gradeType}.json: {grade, url, text}) 여기서 나눈다. 문구는 원문 그대로 둔다.
"""

import json
import re
from pathlib import Path

_END = ("사람", "졸업예정자", "이수예정자", "입상자", "이수자")   # 경로 한 항목의 끝 — 그 전 줄바꿈은 같은 항목의 이어짐
INTRO = "다음 각 호의 어느 하나에 해당하는 사람"


def read_capture(path: Path) -> dict:
    """저장한 캡처 {grade, url, text}. 브라우저 도구가 JSON을 문자열로 한 번 더 감싸 저장하므로 풀어서 읽는다."""
    v = json.loads(Path(path).read_text(encoding="utf-8"))
    return json.loads(v) if isinstance(v, str) else v


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def parse_grade(text: str) -> dict:
    """등급 하나의 본문 → {grade, intro, paths[], unrestricted, definitions[]}."""
    lines = _lines(text)
    m = re.fullmatch(r"(.+?) 응시자격", lines[0])
    if not m:
        raise ValueError(f"응시자격 제목이 아님: {lines[0]!r}")
    cut = lines.index("기타사항") if "기타사항" in lines else len(lines)
    body, notes = lines[1:cut], lines[cut + 1:]
    unrestricted = any("응시자격 제한이 없습니다" in ln for ln in body)
    intro = INTRO if INTRO in body else None
    paths, cur = [], ""
    for ln in body:
        if ln == INTRO or "응시자격 제한이 없습니다" in ln:
            continue
        cur = f"{cur} {ln}".strip()
        if cur.endswith(_END):
            paths.append(cur)
            cur = ""
    if cur:                       # 끝 표시 없이 끝난 항목도 버리지 않는다
        paths.append(cur)
    defs: list[str] = []
    for ln in notes:              # 정의는 `“졸업자등”이란 …` 또는 `「고등교육법」 …`으로 시작하고 앞 항목이 마침표로 끝난다
        if defs and defs[-1].endswith(".") and ln[:1] in "“「":
            defs.append(ln)
        elif defs:
            defs[-1] += " " + ln
        else:
            defs.append(ln)
    return {"grade": m.group(1), "intro": intro, "paths": paths, "unrestricted": unrestricted, "definitions": defs}
