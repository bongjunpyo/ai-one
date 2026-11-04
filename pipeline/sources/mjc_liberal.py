"""명지 교양 자료 수집 (DATA-05) — 원본만 받는다. 변환은 `pipeline.liberal`.

- 교양 > 개설교과목 게시판(menu_idx=2104)의 「N학년도 교양과정 교육과정표 (변경) 안내」 글의 PDF 첨부
  (2025 · 2025 2학기 변경 · 2026, 11-03 확인. 2024 이전 교양표는 이 게시판에 없다)
- 교양 > 교과목 소개(menu_idx=2105) 페이지 — 과목 설명
robots.txt: `User-agent: * Allow: /` (2026-11-03 확인). 요청 사이에 지연을 둔다(mjc_board.DELAY).
"""

import hashlib
import json
import re
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from pipeline.sources.mjc_board import BASE, DELAY, _get, parse_list, parse_view

BOARD = "2104"
INTRO_URL = f"{BASE}/ibuilder.do?menu_idx=2105"
_TITLE = re.compile(r"(\d{4})학년도\s*교양과정\s*교육과정표")


def pick_posts(rows: list[dict]) -> list[dict]:
    """게시판 목록 → 교양과정 교육과정표 글만 (학년도, 글 번호) 순. 같은 학년도의 변경 안내는 뒤 번호."""
    out = [{**r, "year": int(m.group(1))} for r in rows if (m := _TITLE.search(r["title"]))]
    return sorted(out, key=lambda p: (p["year"], p["data_idx"]))


def pick_pdf(attachments: list[dict]) -> dict | None:
    """첨부 중 교양과정 교육과정표 PDF. 글마다 상관없는 옛 첨부(`2014학년도 정시모집 추가안내.hwp`)가 붙어 있다."""
    return next((a for a in attachments if a["filename"].lower().endswith(".pdf")
                 and re.search(r"교양과정\s*교육과정표", a["filename"])), None)


def _save(path: Path, body: bytes) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return {"file": path.name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
            "fetched_at": datetime.now().isoformat(timespec="seconds")}


def crawl(out_dir: Path) -> dict:
    """목록 1쪽(최신 글 10개)의 교양표 PDF + 교과목 소개 페이지 → out_dir + manifest.json."""
    rows = parse_list(_get(f"{BASE}/bbs/data/list.do?menu_idx={BOARD}").decode("utf-8"))
    posts = []
    for p in pick_posts(rows):
        time.sleep(DELAY)
        q = urllib.parse.urlencode({"menu_idx": BOARD, "bbs_mst_idx": p["bbs_mst_idx"], "data_idx": p["data_idx"]})
        view = parse_view(_get(f"{BASE}/bbs/data/view.do?{q}").decode("utf-8"))
        att = pick_pdf(view["attachments"])
        if att is None:
            raise SystemExit(f"{p['title']}: 교양과정 교육과정표 PDF 첨부가 없습니다")
        time.sleep(DELAY)
        q = urllib.parse.urlencode({"bbs_mst_idx": p["bbs_mst_idx"], "data_idx": p["data_idx"],
                                    "attach_idx": att["attach_idx"]})
        body = _get(f"{BASE}/bbs/dataFile/fileDown.do?{q}")
        posts.append({"year": p["year"], "title": view["title"] or p["title"], "data_idx": p["data_idx"],
                      "attach_idx": att["attach_idx"], "filename": att["filename"],
                      **_save(out_dir / f"{p['year']}_{p['data_idx']}.pdf", body)})
    time.sleep(DELAY)
    intro = {"url": INTRO_URL, **_save(out_dir / "intro.html", _get(INTRO_URL))}
    manifest = {"board": f"{BASE}/bbs/data/list.do?menu_idx={BOARD}", "posts": posts, "intro": intro}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest
