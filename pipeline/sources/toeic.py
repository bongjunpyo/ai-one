"""한국TOEIC위원회 시험일정 페이지 → 토익 정기시험 회차.

robots.txt: `/receipt/`를 막지 않는다(막는 곳은 /_common/ · /design/ · /sample/ · /webhook/ · /wellconn/, 2026-10-29 확인).
페이지 한 번만 받는다(로그인 없음). 원문은 data/raw/toeic/ 에 남긴다.

페이지는 앞으로의 회차만 보여 준다 → 저장본과 합쳐 지난 회차를 잃지 않는다(merge_rounds).
토익은 필기 · 실기 구분이 없어 written_* 만 쓴다: 정기접수 → written_reg, 특별추가 → written_reg_extra,
시험일 → written_exam, 성적발표 → written_pass (명세 listCertRounds).
"""

import re
import urllib.request
from datetime import date
from pathlib import Path

SCHEDULE_URL = "https://exam.toeic.co.kr/receipt/examSchList.php"
CERT_ID = "lang-toeic"

_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_TAG = re.compile(r"<[^>]+>")
_DATE = r"(\d{4})\.(\d{2})\.(\d{2})"


class ToeicError(ValueError):
    pass


def fetch(raw_dir: Path, today: date) -> str:
    req = urllib.request.Request(SCHEDULE_URL, headers={"User-Agent": "ai-one-pipeline/0.1 (student project)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8")
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / f"examSchList_{today:%Y%m%d}.html").write_text(text, encoding="utf-8")
    return text


def _text(cell: str) -> str:
    return " ".join(_TAG.sub(" ", cell).split())


def _ymd(m: re.Match, i: int = 1) -> str:
    return f"{m.group(i)}-{m.group(i + 1)}-{m.group(i + 2)}"


def _day(s: str) -> str | None:
    m = re.search(_DATE, s)
    return _ymd(m) if m else None


def _span(label: str, s: str) -> list[str] | None:
    m = re.search(rf"{label}\s*:\s*{_DATE}.*?~\s*{_DATE}", s)
    return [_ymd(m, 1), _ymd(m, 4)] if m else None


def parse_schedule(page: str) -> list[dict]:
    """표의 한 줄 = 한 회차. 한 줄도 못 읽으면 멈춘다(표 구조가 바뀐 것)."""
    out = []
    for row in _ROW.findall(page):
        cells = [_text(c) for c in _CELL.findall(row)]
        seq = re.search(r"제\s*(\d+)\s*회", cells[0]) if len(cells) >= 4 else None
        if not seq:
            continue
        exam, result = _day(cells[1]), _day(cells[2])
        reg = _span("정기접수", cells[3])
        if not (exam and reg):
            raise ToeicError(f"제{seq.group(1)}회 시험일 · 정기접수를 읽지 못함: {cells[1:4]}")
        out.append({
            "impl_year": int(exam[:4]), "impl_seq": int(seq.group(1)), "qualgb": None,
            "description": f"TOEIC 정기시험 ({exam[:4]}년 제{seq.group(1)}회)",
            "written_reg": reg, "written_reg_extra": _span("특별추가", cells[3]),
            "written_exam": [exam, exam], "written_pass": result,
            "practical_reg": None, "practical_exam": None, "practical_pass": None})
    if not out:
        raise ToeicError("시험일정 표에서 회차를 한 줄도 읽지 못함 — 페이지 구조 확인")
    return out


def merge_rounds(old: list[dict], new: list[dict]) -> list[dict]:
    """저장본 + 페이지 → 회차 번호 순. 같은 회차는 페이지 값."""
    by_seq = {r["impl_seq"]: r for r in old} | {r["impl_seq"]: r for r in new}
    return [by_seq[k] for k in sorted(by_seq)]
