"""명지 교육과정 게시판(menu_idx=2207) 수집 — 목록·상세·첨부 다운로드.

robots.txt: `User-agent: * Allow: /` (2026-10-15 확인). 요청 사이에 지연을 둔다.
게시판에는 2016~2026학년도 글이 있다. 목록 제목은 잘리므로(`...`) 학과명은 상세 페이지 제목으로 정한다.
"""

import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = "https://www.mjc.ac.kr"
MENU = "2207"
DELAY = 1.5  # 초. 학교 서버 부담을 줄인다

_ROW = re.compile(r"fn_view\('(BM\w+)','(BD\w+)','[^']*'\);\">\s*([^<\n]+?)\s*(?:\n|<)")
_OG_TITLE = re.compile(r'og:title" content="[^"]*?:\s*([^"]+?)"')
_ATTACH = re.compile(r"fn_egov_downFile\('BM\w+','BD\w+','(BF\w+)'\)\">\s*([^<]+?)\s*</a>")
PROGRAMS = {"계약학과": "contract", "전공심화": "advanced"}


def parse_list(html: str) -> list[dict]:
    seen, rows = set(), []
    for mst, idx, title in _ROW.findall(html):
        if idx not in seen:
            seen.add(idx)
            rows.append({"bbs_mst_idx": mst, "data_idx": idx, "title": title})
    return rows


def parse_view(html: str) -> dict:
    m = _OG_TITLE.search(html)
    return {
        "title": m.group(1).strip() if m else None,
        "attachments": [{"attach_idx": a, "filename": f} for a, f in _ATTACH.findall(html)],
    }


def parse_title(title: str) -> dict | None:
    """`2026학년도_전공심화 교과과정표_컴퓨터공학과` → {year, program, unit}. 교육과정 글이 아니면 None."""
    m = re.match(r"\s*(\d{4})학년도", title)
    if not m or not re.search(r"교[과육]과정", title):
        return None
    program = next((v for k, v in PROGRAMS.items() if k in title), "regular")
    if (p := re.search(r"\(([^()]+)\)\s*$", title)):
        unit = p.group(1)
    elif "_" in title[m.end():].lstrip("_"):
        unit = title.rsplit("_", 1)[1]
    else:
        unit = re.sub(r"교[과육]과정표?.*$", "", title[m.end():]).strip(" _")
    return {"year": int(m.group(1)), "program": program, "unit": unit.strip()}


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "ai-one-pipeline/0.1 (student project)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def crawl(out_dir: Path, years: set[int], programs: set[str], max_pages: int = 62) -> list[dict]:
    """목록을 앞에서부터 훑어 대상 연도·과정 글의 첨부를 받는다. 최소 연도보다 오래된 글만 남으면 멈춘다."""
    manifest, min_year = [], min(years)
    for page in range(1, max_pages + 1):
        q = urllib.parse.urlencode({"menu_idx": MENU, "pageIndex": page})
        rows = parse_list(_get(f"{BASE}/bbs/data/list.do?{q}").decode("utf-8"))
        time.sleep(DELAY)
        listed = [y for r in rows if (y := re.match(r"(\d{4})학년도", r["title"]))]
        for r in rows:
            short = parse_title(r["title"].replace("...", ""))
            if not short or short["year"] not in years or short["program"] not in programs:
                continue
            q = urllib.parse.urlencode({"menu_idx": MENU, **{k: r[k] for k in ("bbs_mst_idx", "data_idx")}})
            view = parse_view(_get(f"{BASE}/bbs/data/view.do?{q}").decode("utf-8"))
            time.sleep(DELAY)
            info = parse_title(view["title"] or r["title"]) or short
            for att in view["attachments"]:
                ext = Path(att["filename"]).suffix.lower()
                q = urllib.parse.urlencode({**{k: r[k] for k in ("bbs_mst_idx", "data_idx")},
                                            "attach_idx": att["attach_idx"]})
                body = _get(f"{BASE}/bbs/dataFile/fileDown.do?{q}")
                time.sleep(DELAY)
                path = out_dir / str(info["year"]) / info["program"] / f"{info['unit']}_{att['attach_idx']}{ext}"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(body)
                manifest.append({**info, "title": view["title"], "data_idx": r["data_idx"],
                                 "attach_idx": att["attach_idx"], "filename": att["filename"],
                                 "file": str(path.relative_to(out_dir)), "bytes": len(body),
                                 "sha256": hashlib.sha256(body).hexdigest(),
                                 "fetched_at": datetime.now().isoformat(timespec="seconds")})
        if listed and all(int(y.group(1)) < min_year for y in listed):
            break
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
    return manifest
