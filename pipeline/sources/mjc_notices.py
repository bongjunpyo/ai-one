"""명지 공지사항 · 학사공지 · 학사일정 수집 (DATA-02) — 챗봇 검색 자료.

robots.txt: `User-agent: * Allow: /` (2026-11-24 확인). 요청 사이에 지연을 둔다. 로그인이 필요한 곳은 받지 않는다.
교육과정 게시판(mjc_board)과 같은 게시판 구조다. 목록 제목은 잘리므로(`...`) 제목은 글 보기의 것을 쓴다.
본문이 그림뿐인 공지가 있다 — 글자는 제목 · 첨부 파일 이름만 남는다(`images`로 센다).
공지 본문에는 사람 이름이 나올 수 있어 notices.json은 Git에 올리지 않는다(.gitignore). 학사일정은 올린다.
"""

import hashlib
import html as _html
import re
import time
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

BASE = "https://www.mjc.ac.kr"
DELAY = 1.5                                   # 초. 학교 서버 부담을 줄인다
UA = "ai-one-pipeline/0.1 (student project)"
BOARDS = {"notice": ("66", "BM0000000026"), "academic": ("169", "BM0000000025")}   # source → (menu_idx, bbs_mst_idx)
SCHEDULE_MENU = "104"

_TR = re.compile(r"<tr([^>]*)>(.*?)</tr>", re.S)
_VIEW = re.compile(r"fn_view\('(BM\w+)','(BD\w+)','[^']*'\);\">(.*?)</a>", re.S)
_TD = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_ATTACH = re.compile(r"fn_egov_downFile\('BM\w+','BD\w+','BF\w+'\)\">\s*([^<]+?)\s*</a>")
_SCHED = re.compile(r"<h4>(\d{4})\.(\d{2})\.(\d{2})~(\d{4})\.(\d{2})\.(\d{2})</h4>\s*<p>([^<]+)</p>")


def html_to_text(fragment: str) -> str:
    """본문 HTML → 글자. 문단 · 줄 · 표의 행은 줄바꿈, 표의 칸은 빈칸."""
    s = re.sub(r"<(script|style)\b.*?</\1>", "", fragment, flags=re.S | re.I)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"</(td|th)>", " ", s, flags=re.I)
    s = re.sub(r"<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", s, flags=re.I)
    s = _html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in s.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", "", s, flags=re.S))).strip()


def parse_list(html: str) -> list[dict]:
    rows = []
    for attrs, tr in _TR.findall(html):
        m = _VIEW.search(tr)
        d = _DATE.search(tr[m.end():]) if m else None
        if not m or not d:
            continue
        tds = [_clean(x) for x in _TD.findall(tr[m.end():])]
        cells = [x for x in tds if x and not _DATE.fullmatch(x) and not x.isdigit()]
        rows.append({"bbs_mst_idx": m.group(1), "data_idx": m.group(2), "pinned": "cell_notice" in attrs,
                     "title": _clean(m.group(3)), "author": cells[0] if cells else None,
                     "posted_on": date(*map(int, d.groups()))})
    return rows


def parse_view(html: str) -> dict:
    i = html.find('<div class="board_view">')
    seg = html[i:] if i >= 0 else html
    title = re.search(r'<h2 class="tit">(.*?)</h2>', seg, re.S)
    author = re.search(r"작성자</th>\s*<td[^>]*>(.*?)</td>", seg, re.S)
    posted = re.search(r"날짜</th>\s*<td[^>]*>\s*(\d{4})-(\d{2})-(\d{2})", seg)
    memo = re.search(r'<div class="memo" id="divMemo">(.*?)</div>\s*</div>\s*(?:<!-- //board_view -->|$)', seg, re.S) \
        or re.search(r'<div class="memo" id="divMemo">(.*)', seg, re.S)
    body_html = re.sub(r"<!--.*?-->", "", memo.group(1), flags=re.S) if memo else ""     # 주석 안의 견본 그림은 세지 않는다
    return {"title": _clean(title.group(1)) if title else None,
            "author": _clean(author.group(1)) or None if author else None,
            "posted_on": date(*map(int, posted.groups())) if posted else None,
            "body": html_to_text(body_html),
            "images": len(re.findall(r"<img\b", body_html, re.I)),
            "attachments": [_html.unescape(f) for f in _ATTACH.findall(seg)]}


def parse_schedule(html: str) -> list[dict]:
    return [{"title": _html.unescape(t).strip(), "starts_on": date(int(a), int(b), int(c)), "ends_on": date(int(d), int(e), int(f))}
            for a, b, c, d, e, f, t in _SCHED.findall(html)]


def schedule_key(item: dict) -> str:
    """학사일정에는 글 번호가 없다 — 시작일 + (기간 · 이름) 해시로 키를 만든다."""
    h = hashlib.sha1(f"{item['starts_on']}|{item['ends_on']}|{item['title']}".encode()).hexdigest()[:10]
    return f"{item['starts_on']}-{h}"


def _get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def view_url(menu: str, mst: str, idx: str) -> str:
    return f"{BASE}/bbs/data/view.do?menu_idx={menu}&bbs_mst_idx={mst}&data_idx={idx}"


def collect(boards: dict, since: date, raw_dir: Path | None = None, get=_get, delay: float = DELAY,
            max_pages: int = 60) -> list[dict]:
    """게시판을 앞쪽부터 훑어 since 이후 글의 본문을 받는다. 고정 공지는 날짜와 상관없이 한 번만.
    목록은 새 글부터라, 일반 글 중 since보다 오래된 것이 나온 쪽에서 멈춘다."""
    out, seen = [], set()
    for source, (menu, mst) in boards.items():
        for page in range(1, max_pages + 1):
            rows = parse_list(get(f"{BASE}/bbs/data/list.do?menu_idx={menu}&pageIndex={page}"))
            time.sleep(delay)
            normal = [r for r in rows if not r["pinned"]]
            for r in rows:
                key = (source, r["data_idx"])
                if key in seen or (not r["pinned"] and r["posted_on"] < since):
                    continue
                seen.add(key)
                url = view_url(menu, r["bbs_mst_idx"], r["data_idx"])
                raw = get(url)
                time.sleep(delay)
                if raw_dir:
                    f = raw_dir / source / f"{r['data_idx']}.html"
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_text(raw, encoding="utf-8")
                v = parse_view(raw)
                out.append({"school_id": "mjc", "source": source, "data_idx": r["data_idx"],
                            "title": v["title"] or r["title"], "body": v["body"], "attachments": v["attachments"],
                            "images": v["images"], "url": url, "author": v["author"] or r["author"],
                            "posted_on": (v["posted_on"] or r["posted_on"]).isoformat(), "pinned": r["pinned"]})
            if not normal or min(r["posted_on"] for r in normal) < since:
                break
    return out


def collect_schedule(terms: list[tuple[int, int]], get=_get, delay: float = DELAY) -> list[dict]:
    """(학년도, 학기)별 학사일정. 같은 일정이 두 학기 화면에 나오면 한 번만."""
    out = {}
    for year, hakgi in terms:
        html = get(f"{BASE}/collegeService/schedule.do?menu_idx={SCHEDULE_MENU}&year={year}&hakgi={hakgi}")
        time.sleep(delay)
        for it in parse_schedule(html):
            out[schedule_key(it)] = {"school_id": "mjc", "source": "schedule", "data_idx": schedule_key(it),
                                     "title": it["title"], "starts_on": it["starts_on"].isoformat(),
                                     "ends_on": it["ends_on"].isoformat(),
                                     "url": f"{BASE}/collegeService/schedule.do?menu_idx={SCHEDULE_MENU}"}
    return sorted(out.values(), key=lambda x: (x["starts_on"], x["title"]))


def report(notices: list[dict], schedule: list[dict]) -> dict:
    posted = sorted(n["posted_on"] for n in notices)
    return {"notices": len(notices), "by_source": dict(sorted(Counter(n["source"] for n in notices).items())),
            "empty_body": sum(1 for n in notices if not n["body"]),
            "with_images": sum(1 for n in notices if n["images"]),
            "posted": [posted[0], posted[-1]] if posted else [], "schedule": len(schedule)}
