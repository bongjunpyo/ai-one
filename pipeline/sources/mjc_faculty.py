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
_ENUM = re.compile(r"(?:으로는|로는)\s+(.+?)\s+등(?:\s|$)")   # 문장 속 나열: `종류로는 A, B, C 등 …`
# 문장 끝 = 서술 어미. 아무 `다`나 보지 않는다 — 회사명(`㈜우리다`)도 `다`로 끝난다
_PROSE_END = re.compile(r"(?:니다|[있없한하이된되았었였했겠]다)\.?$")


def _split_outside_parens(text: str) -> list[str]:
    """쉼표(와 `A. B`의 마침표)로 나누되 괄호 안(`조종자(1종, 2종)`)에서는 나누지 않는다."""
    parts, depth, cur = [], 0, ""
    for i, ch in enumerate(text):
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if depth <= 0 and (ch in ",、" or (ch == "." and re.match(r"\s+[가-힣]", text[i + 1:]))):
            parts.append(cur)
            cur, depth = "", 0
        else:
            cur += ch
    return parts + [cur]


def _sentences(line: str) -> list[str]:
    """한 줄 → 문장들. `…다.` 뒤에서 나누되 괄호 안 마침표(`(…가능합니다. 실습 필수)`)는 그대로 둔다."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(line):
        depth = max(depth + {"(": 1, ")": -1}.get(ch, 0), 0)
        if ch == "." and depth == 0 and line[i - 1:i] == "다" and (i + 1 == len(line) or line[i + 1].isspace()):
            out.append(line[start:i + 1])
            start = i + 1
    return [x for x in out + [line[start:]] if x.strip()]


def _raw_items(lines: list[str]) -> tuple[list[str], list[str]]:
    """→ (항목 후보[], 메모[]). 메모: 대괄호 안내(`[유의사항: …]`)와 `…다.`로 끝나는 문장."""
    lines = [ln for ln in lines if not ln.startswith(("*", "※")) and not _LABEL.search(ln.lstrip("-• "))]
    # 줄마다: `(국가자격증)` 분류 꼬리표, `…자격증(교육과정 이수 시) :` 같은 머리말 제거 (괄호 안 콜론은 남김)
    lines = [re.sub(r"^\((국가|민간|국가공인|공인)?\s*자격증?\)\s*", "", ln) for ln in lines]
    lines = [re.sub(r"^[^,:()]{0,40}?자격증\s*\([^)]*\)\s*:\s*", "", ln) for ln in lines]
    lines = [ln[m.end():] if (m := re.match(r"[^,:()]{0,30}:\s*", ln)) else ln for ln in lines]
    # 줄 중간의 `※ 주석` 제거, 대괄호 안내는 메모로
    lines = [re.sub(r"\s*※.*$", "", ln) for ln in lines]
    notes = [n.strip() for ln in lines for n in re.findall(r"\[([^\]]*)\]", ln)]
    lines = [re.sub(r"\s*\[[^\]]*\]", "", ln) for ln in lines]
    items: list[str] = []
    for sent in (x.strip() for ln in lines for x in _sentences(ln)):   # 줄마다 — 맺음말 한 줄이 목록을 삼키지 않게
        if _PROSE_END.search(sent):   # 문장 → 메모. 그 안의 나열(`종류로는 A, B 등`)만 항목
            enum = _ENUM.search(sent)
            items += _split_outside_parens(enum.group(1)) if enum else []
            notes.append(sent.rstrip(" ."))
            continue
        items += _items_of(sent)
    return [i.strip() for i in items if i.strip()], notes


def _items_of(text: str) -> list[str]:
    """`A, B. C 등` → [A, B, C] — 마침표로 이은 항목도 나눈다."""
    items: list[str] = []
    for i in _split_outside_parens(text):
        i = re.sub(r"\s+등(\s.*)?$", "", i.strip(" -•"))
        if items and re.fullmatch(r"[A-Z0-9]{1,2}", i):  # `Module A, B, C`의 조각
            items[-1] += f", {i}"
        elif i:
            items.append(i)
    return items


def split_certificates(lines: list[str]) -> tuple[list[str], list[str]]:
    """자격증 목록 → (항목[], 문장 메모[]). `…있습니다`처럼 문장으로 끝나는 것은 항목이 아니다."""
    raw, notes = _raw_items(lines)
    items: list[str] = []
    for i in raw:
        (notes if _PROSE_END.search(i) else items).append(i.rstrip("."))
    return items, notes


def _split_list(lines: list[str]) -> list[str]:
    return split_certificates(lines)[0]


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
    page = page.split('<h3 class="tit_2"', 1)[0]   # 본문 끝: 뒤는 탭(교수진소개)·학과 목록·주소 꼬리말
    h1 = re.search(r'<h1 class="section_tit"[^>]*>(.*?)</h1>', page, re.S)
    secs = _sections(page)
    found = {k: _find(secs, k) for k in SECTIONS}
    talent = _talent(found["talent_types"] or "")
    return {
        "dept_name": " ".join(_text(h1.group(1))) if h1 else None,
        "certificates": split_certificates(_text(found["certificates"]))[0] if found["certificates"] else [],
        "certificates_note": split_certificates(_text(found["certificates"]))[1] if found["certificates"] else [],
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


def load_raw(raw_dir) -> list[dict]:
    """이전에 저장한 학과 페이지 원문으로 다시 파싱한다(재수집 없이 파서·사전만 바뀐 경우)."""
    from pathlib import Path

    out = []
    for f in sorted(Path(raw_dir).glob("[A-Z][0-9][0-9].html")):
        page = f.read_text(encoding="utf-8")
        info = parse_faculty(page)
        if info["dept_name"]:
            out.append({"code": f.stem, "url": f"{BASE}?facultyType={f.stem}&facultyContent=01", "html": page, **info})
    return out
