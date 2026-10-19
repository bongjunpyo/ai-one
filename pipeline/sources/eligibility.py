"""Q-Net 「응시자격별 안내」(www.q-net.or.kr/crf006.do?id=crf00603) → 등급별 응시 경로·용어 정의.

페이지는 화면에서 스크립트로 채워져 원문 HTML에는 본문이 없다 → 브라우저에 표시된 본문 텍스트를 등급별로 저장해 두고
(data/raw/qnet/eligibility/elig_{gradeType}.json: {grade, url, text}) 여기서 나눈다. 문구는 원문 그대로 둔다.
"""

import json
import re
from pathlib import Path

_END = ("사람", "졸업예정자", "이수예정자", "입상자", "이수자")   # 경로 한 항목의 끝 — 그 전 줄바꿈은 같은 항목의 이어짐
INTRO = "다음 각 호의 어느 하나에 해당하는 사람"
_TERM = re.compile(r"^“([^”]+)”(?:이)?란\s")     # `“졸업예정자”란 …` — 문장 맨 앞의 따옴표 용어만 정의 대상


# 전문대 학생에게 보여 줄 한두 문장 요약 — 아래 paths 원문을 줄인 것이고, 기준은 항상 paths(원문)다
SUMMARY = {
    "기능사": "응시 자격에 제한이 없습니다.",
    "산업기사": ("관련학과의 전문대학(2·3년제) 졸업자나 졸업예정자(필기시험일 현재 최종 학년 재학 중)부터 응시할 수 있습니다. "
              "그 밖에 기능사 이상 자격 취득 후 같은 직무분야 실무 1년, 같은 직무분야 실무 2년, "
              "다른 종목의 산업기사 이상 자격 취득자 등도 응시할 수 있습니다."),
    "기사": ("전문대학 졸업(예정)자만으로는 응시할 수 없습니다. 산업기사 이상 자격 취득 후 같은 직무분야 실무 1년, "
            "3년제 전문대학 관련학과 졸업 후 실무 1년, 2년제 졸업 후 실무 2년, 같은 직무분야 실무 4년 등이 필요합니다. "
            "관련학과의 대학 졸업자나 졸업예정자(전공심화 학사학위 포함)는 바로 응시할 수 있습니다."),
}


def classify_path(label: str) -> dict:
    """경로 한 항목 → {label, kind, judgeable}. judgeable = 서비스 데이터(내 학과·학년·취득 자격)로 판정할 수 있는가.
    실무경력·훈련과정·대회 입상·외국 자격은 서비스가 알 수 없으므로 판정하지 않는다."""
    if "외국에서" in label:
        kind = "foreign"
    elif "대회" in label and "입상" in label:
        kind = "competition"
    elif "실무에 종사" in label:          # 자격·학력에 경력이 붙는 경로도 경력이 필요하다
        kind = "experience"
    elif "졸업" in label:
        kind = "education"
    elif "이수" in label:
        kind = "training"
    elif "자격을 취득" in label:
        kind = "cert"
    else:
        kind = "other"
    return {"label": label, "kind": kind, "judgeable": kind in ("education", "cert")}


def read_capture(path: Path) -> dict:
    """저장한 캡처 {grade, url, text}. 브라우저 도구가 JSON을 문자열로 한 번 더 감싸 저장하므로 풀어서 읽는다."""
    v = json.loads(Path(path).read_text(encoding="utf-8"))
    return json.loads(v) if isinstance(v, str) else v


def split_definition(text: str) -> dict:
    """정의 한 문장 → {term, text}. 용어는 문장 맨 앞 `“용어”(이)란`에서만 뽑고 없으면 None(예: `「고등교육법」 …`).
    text는 원문 문장 그대로 둔다(용어를 떼지 않음)."""
    m = _TERM.match(text)
    return {"term": m.group(1) if m else None, "text": text}


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def parse_grade(text: str) -> dict:
    """등급 하나의 본문 → {grade, intro, paths[], unrestricted, definitions[{term, text}]}."""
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
    return {"grade": m.group(1), "intro": intro, "paths": [classify_path(x) for x in paths],
            "unrestricted": unrestricted, "definitions": [split_definition(x) for x in defs]}
