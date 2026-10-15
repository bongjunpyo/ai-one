"""명지 학과 소개 페이지(facultyIntro.do) → 자격증·진로·인재양성유형·참여산업체.

페이지 구성은 전 학과가 같고(h2 절 제목) 표기만 조금씩 다르다. 없는 절은 지어내지 않고
`missing_sections`에 적는다. 코드 목록은 공개되지 않아 A~G × 01~15를 탐색한다.
"""

import html as _html
import re
import time
import urllib.error
import urllib.request

BASE = "https://www.mjc.ac.kr/faculty/facultyIntro.do"
DELAY = 1.0
SECTIONS = {
    "certificates": ("취득 자격증", "취득가능 자격증", "자격증 취득"),
    "careers": ("교육활동 및 진로", "취업 및 진로", "전공 및 취업분야"),
    "talent_types": ("인재양성유형",),
    "partners": ("참여산업체",),
}
_BLOCK = re.compile(r"</?(p|br|li|div|tr|ul|ol|h\d)[^>]*>", re.I)


def _text(fragment: str) -> list[str]:
    s = _BLOCK.sub("\n", fragment)
    s = _html.unescape(re.sub(r"<[^>]+>", " ", s))
    return [" ".join(line.split()) for line in s.split("\n") if line.strip()]


def _sections(page: str) -> dict[str, str]:
    parts = re.split(r'<h2 class="tiH2[^"]*"[^>]*>(.*?)</h2>', page, flags=re.S)
    return {" ".join(_text(parts[i])): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def _find(secs: dict[str, str], key: str) -> str | None:
    return next((v for k, v in secs.items() if any(k.startswith(n) for n in SECTIONS[key])), None)


_LABEL = re.compile(r"(응시|취득)\s*가능\s*자격증\s*:?$")


def _split_list(lines: list[str]) -> list[str]:
    """줄·쉼표로 나뉜 목록 → 항목[]. `※`/`*` 주석 줄과 `응시가능 자격증` 같은 제목 줄은 버린다."""
    lines = [ln for ln in lines if not ln.startswith(("*", "※")) and not _LABEL.search(ln.lstrip("-• "))]
    text = ", ".join(lines)
    if (m := re.match(r"[^,:]{0,30}:\s*", text)):
        text = text[m.end():]
    items = [re.sub(r"\s+등(\s.*)?$", "", i.strip(" -•")) for i in re.split(r"[,、]", text)]
    return [i for i in items if i]


def _talent(fragment: str) -> list[dict]:
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", fragment, re.S):
        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)
        if len(cells) < 2:
            continue
        name = " ".join(_text(cells[0]))
        if name == "인재양성유형":
            continue
        if len(cells) >= 3:
            job, desc = " ".join(_text(cells[1])), " ".join(_text(cells[2]))
        else:
            b = re.search(r"<b[^>]*>(.*?)</b>", cells[1], re.S)
            job = " ".join(_text(b.group(1))) if b else None
            desc = " ".join(_text(cells[1]))
            if job and desc.startswith(job):
                desc = desc[len(job):].lstrip(" ：:")
        out.append({"name": name, "ncs_job": job or None, "description": desc})
    return out


def parse_faculty(page: str) -> dict:
    page = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>", "", page, flags=re.S | re.I)
    h1 = re.search(r'<h1 class="section_tit"[^>]*>(.*?)</h1>', page, re.S)
    secs = _sections(page)
    found = {k: _find(secs, k) for k in SECTIONS}
    talent = _talent(found["talent_types"] or "")
    return {
        "dept_name": " ".join(_text(h1.group(1))) if h1 else None,
        "certificates": _split_list(_text(found["certificates"])) if found["certificates"] else [],
        "careers_text": " ".join(ln for ln in _text(found["careers"] or "") if not ln.startswith("※")) or None,
        "talent_types": talent,
        "talent_text": None if talent else (" ".join(_text(found["talent_types"] or "")) or None),
        "partners": _split_list(_text(found["partners"])) if found["partners"] else [],
        "missing_sections": [k for k in ("certificates", "careers", "talent_types") if not found[k]],
    }


def crawl(prefixes: str = "ABCDEFG", numbers: range = range(1, 16)) -> list[dict]:
    """코드를 탐색해 존재하는 학과 페이지만 파싱한다. 원문 HTML도 함께 돌려준다(보관용)."""
    out = []
    for p in prefixes:
        for n in numbers:
            code = f"{p}{n:02d}"
            req = urllib.request.Request(f"{BASE}?facultyType={code}&facultyContent=01",
                                         headers={"User-Agent": "ai-one-pipeline/0.1 (student project)"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    page = r.read().decode("utf-8", errors="ignore")
            except urllib.error.HTTPError as e:
                if e.code != 404:  # 없는 코드는 404 — 그 외 오류는 숨기지 않는다
                    raise
                continue
            finally:
                time.sleep(DELAY)
            info = parse_faculty(page)
            if info["dept_name"]:
                out.append({"code": code, "url": req.full_url, "html": page, **info})
    return out
