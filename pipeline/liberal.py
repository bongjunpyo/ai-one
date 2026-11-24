"""명지 교양 교육과정표(PDF) · 교양 교과목 소개(웹) → 교양 과목 (DATA-05). 결정론 — LLM 없음.

- 표는 학년도마다 열 구성이 다르다(2025: 직업기초 · 핵심역량 4C · 편성체계 BUILD / 2026: 수업연한 · 핵심역량 ACT ·
  교양교육체계 MADE). 그래서 열 번호가 아니라 헤더 글자로 읽는다. 다음 쪽으로 이어지는 표(헤더 없음)는 앞 표의 열을 쓴다.
- 읽은 행 수는 표 아래 소계와 맞춰 본다 — 다르면 이슈.
- 학과명이 `교양`(2026) · `교육과정혁신팀`(2025)이면 모든 학과 공통 교양, 아니면 그 학과 교양(편성학년 · 학기가 있음).
- 교육과정(입학년도)에 넣는 규칙은 `assign` — 공통 교양은 재학 중인 학년도에 열린 것, 학과 교양은 그 학년도 · 학년에 맞는 입학년도.
"""

import html as _html
import re

from pipeline.curriculum import MARKS, _semester
from pipeline.ids import course_slug
from pipeline.normalize import norm
from pipeline.sources.mjc_curricula import PREFIX

# 학점교류(2025 표, 다른 대학 개설 교양을 학점으로 인정)는 본과정 공통 교양으로 — 체크할 수 있게. 계약학과는 서비스 밖이라 교육과정이 없다
PROGRAM = {"본과정": "regular", "전공심화과정": "advanced", "학점교류": "regular", "조기취업형계약학과": "contract"}
COMMON_DEPTS = {"교양", "교육과정혁신팀"}
# NCS 직업기초능력 10개 — 표의 「관련 직업기초」가 이 밖이면 보고서에 남긴다(값은 그대로 둔다)
NCS_BASIC = ("의사소통능력", "수리능력", "문제해결능력", "자기개발능력", "자원관리능력", "대인관계능력", "정보능력",
             "기술능력", "조직이해능력", "직업윤리")
_COUNT = re.compile(r"(\d+)개\s*교과목")


def _join(cell) -> str:
    """셀 안 줄바꿈은 줄 넘김 흔적이라 붙이고, 남은 공백은 하나로."""
    return " ".join(re.sub(r"\s*\n\s*", "", str(cell or "")).split())


def _key(cell) -> str:
    return re.sub(r"\s", "", str(cell or ""))


def _int(s: str) -> int | None:
    m = re.search(r"\d+", s)
    return int(m.group()) if m else None


def split_list(cell) -> list[str]:
    """`의사소통능력, 대인⏎관계능력` · `헌신/의사소통/⏎전문성` → 항목[]. 역량 이름 안 공백은 뺀다(`기술변화 대응력`)."""
    return [t for p in re.split(r"[,/]", str(cell or "")) if (t := _key(p))]


def grade_of(cell) -> int | None:
    m = re.fullmatch(r"(\d)학년", _key(cell))
    return int(m.group(1)) if m else None


# ── 표 ───────────────────────────────────────────────────

def _header_cols(header: list[list]) -> dict[str, int]:
    """헤더 줄(1~3줄)의 글자로 필드 → 열 번호. 1줄의 묶음 제목(`1학기` 등)은 오른쪽 빈칸으로 이어 붙인다."""
    width = max(len(r) for r in header)
    rows = [[_key(r[j]) if j < len(r) else "" for j in range(width)] for r in header]
    group = ""
    cols: dict[str, int] = {}
    for j in range(width):
        group = rows[0][j] or group
        parts = [group] + [r[j] for r in rows[1:]]

        def put(field):
            cols.setdefault(field, j)

        top = rows[0][j]
        if top in ("구분", "수업연한", "편성학년", "학과명", "교과목명", "이수구분", "편성학기", "원격강좌"):
            put({"구분": "program", "수업연한": "years", "편성학년": "grade", "학과명": "dept", "교과목명": "name",
                 "이수구분": "kind", "편성학기": "semester", "원격강좌": "remote"}[top])
        elif top.startswith("편성학점"):
            put("credits")
        elif top.startswith("관련핵심역량"):
            put("core")
        elif top.startswith(("교양교육체계", "교육과정편성체계")):
            put("area")
        elif "하위핵심역량" in parts:
            put("sub")
        elif "관련직업기초" in parts:
            put("basic")
        elif "NCS사용여부" in parts:
            put("ncs")
        elif group in ("1학기", "2학기") and ("이론" in parts or "실습" in parts):
            put(f"{'theory' if '이론' in parts else 'practice'}{group[0]}")
    return cols


def _course(row: list, cols: dict[str, int], year: int) -> dict:
    def cell(f):
        i = cols.get(f)
        return row[i] if i is not None and i < len(row) and row[i] else ""

    dept_raw = str(cell("dept")).strip()
    semester, _, offered = _semester(_key(cell("semester")))
    term = "1" if _key(cell("theory1")) or _key(cell("practice1")) else "2"
    return {
        "program": PROGRAM[_key(cell("program"))],
        "exchange": _key(cell("program")) == "학점교류",
        "dept": None if _key(dept_raw) in COMMON_DEPTS else _join(dept_raw),
        "dept_raw": dept_raw,
        "grade": grade_of(cell("grade")),
        "name": _join(cell("name")),
        "kind": _key(cell("kind")),
        "credits": _int(_key(cell("credits"))),
        "semester": semester,
        "offered_semesters": offered,
        "theory_hours": _int(_key(cell(f"theory{term}"))),
        "practice_hours": _int(_key(cell(f"practice{term}"))),
        "ncs": _key(cell("ncs")) in MARKS,
        "remote": _key(cell("remote")) in MARKS,
        "competencies": {"year": year, "core": split_list(cell("core")), "sub": split_list(cell("sub")),
                         "basic_skills": split_list(cell("basic")), "area": _key(cell("area")) or None},
    }


def _read_table(rows: list[list], year: int, cols: dict | None) -> tuple[list[dict], int, int, dict | None]:
    """표 하나 → (과목[], 소계 합, 합계 합, 열). 헤더가 없으면 받은 열로 읽는다(이어지는 쪽)."""
    if rows and _key(rows[0][0]) == "구분":
        end = next((i for i, r in enumerate(rows) if _key(r[0]) in PROGRAM), len(rows))
        cols = _header_cols(rows[:end])
        rows = rows[end:]
    if cols is None:
        return [], 0, 0, None
    courses, subtotal, total = [], 0, 0
    for r in rows:
        keys = [_key(c) for c in r]
        if "소계" in keys or "합계" in keys:
            n = next((int(m.group(1)) for c in keys if (m := _COUNT.search(c))), 0)
            subtotal += n if "소계" in keys else 0
            total += n if "합계" in keys else 0
        elif keys and keys[0] in PROGRAM and _key(r[cols["name"]] if cols["name"] < len(r) else ""):
            courses.append(_course(r, cols, year))
    return courses, subtotal, total, cols


def _check(courses: list[dict], subtotal: int, total: int) -> list[str]:
    issues = [f"{f} unreadable: {c['name']}" for c in courses for f in ("credits", "semester") if c[f] is None]
    issues += [f"grade unreadable: {c['dept']} {c['name']}" for c in courses if c["dept"] and c["grade"] is None]
    expected = subtotal or total
    if not courses:
        issues.append("no courses found")
    elif not expected:
        issues.append("no subtotal row")
    elif expected != len(courses):
        issues.append(f"rows {len(courses)} != subtotal {expected}")
    return issues


def parse_rows(rows: list[list], year: int) -> tuple[list[dict], list[str]]:
    """표 하나(헤더 포함)만 읽는다 — 소계까지 같은 표에 있을 때."""
    courses, subtotal, total, _ = _read_table(rows, year, None)
    return courses, _check(courses, subtotal, total)


def parse_pdf(path, year: int) -> tuple[list[dict], list[str]]:
    import pdfplumber

    courses, subtotal, total, cols = [], 0, 0, None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                found, s, t, cols = _read_table(table, year, cols)
                courses += found
                subtotal += s
                total += t
    return courses, _check(courses, subtotal, total)


# ── 학과 · 소개 ───────────────────────────────────────────

def resolve_depts(school: str, program: str, cell: str, units: dict, aliases: dict) -> list[str] | None:
    """교양표 학과명 → dept_id[]. 셀 전체 → 마지막 줄(`뷰티매니지먼트과⏎헤어디자인전공`의 전공 이름) → 사람이 정한 별칭.
    못 찾으면 None(추측하지 않는다 — 보고서에 남긴다)."""
    lines = [ln.strip() for ln in str(cell).split("\n") if ln.strip()]
    if not lines:
        return None
    names = units.get(program, {})
    for cand in dict.fromkeys(["".join(lines), lines[-1]]):
        slug = next((s for s, ns in names.items() if norm(cand) in map(norm, ns)), None)
        if slug:
            return [f"{school}-{PREFIX[program]}{slug}"]
    whole = norm("".join(lines))
    for name, slugs in aliases.get(program, {}).items():
        if norm(name) == whole:
            return [f"{school}-{PREFIX[program]}{s}" for s in slugs]
    return None


_NAME = re.compile(r"^(.*?)\s*\(\s*([^()]*?)\s*\)\s*$")
# 문단 · 줄바꿈 태그만 공백 — 글자 모양 태그(span 등)는 단어 중간에도 있어 그냥 지운다(`<span>사</span><span>물인터넷`)
_BLOCK = re.compile(r"<(?:/?(?:p|div|li|tr|td|th)|br)\b[^>]*>")


def parse_intro(page: str) -> dict[str, dict]:
    """교양 > 교과목 소개 표 → {course_slug: {name, name_en, description}}."""
    m = re.search(r"<table.*?</table>", page, re.S)
    out: dict[str, dict] = {}
    for tr in re.findall(r"<tr.*?</tr>", m.group(0) if m else "", re.S):
        cells = [" ".join(_html.unescape(re.sub(r"<[^>]+>", "", re.sub(_BLOCK, " ", c))).split())
                 for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
        if len(cells) < 2 or not cells[1] or cells[0] == "교과목":
            continue
        nm = _NAME.match(cells[0])
        name, en = (nm.group(1), nm.group(2) or None) if nm and nm.group(1) else (cells[0], None)
        out[course_slug(name)] = {"name": name, "name_en": en, "description": cells[1]}
    return out


# ── 합치기 · 교육과정에 넣기 ──────────────────────────────

COMPETENCY_LISTS = ("core", "sub", "basic_skills")


def complete_clipped(courses: list[dict]) -> dict[str, dict[str, str]]:
    """2025 PDF는 칸이 좁아 마지막 항목이 잘려 있다(`정보능` · `글로벌`, 남은 글자는 PDF에 없다). 잘림은 칸 끝에서만
    생기므로 마지막 항목만 본다. 뒤에 구분자가 오는 항목(어느 칸에서든 마지막이 아닌 것)은 잘리지 않은 것 —
    마지막 항목이 그런 항목이면 그대로, 아니면 그런 항목 중 그것으로 시작하는 것이 하나뿐일 때만 바꾼다.
    과목 dict의 competencies를 새 dict로 바꾸고 바꾼 것을 돌려준다."""
    done: dict[str, dict[str, str]] = {}
    for f in COMPETENCY_LISTS:
        whole = {t for c in courses for t in (c.get("competencies") or {}).get(f, [])[:-1]}
        for c in courses:
            items = (c.get("competencies") or {}).get(f, [])
            if not items or items[-1] in whole:
                continue
            cand = [u for u in whole if u.startswith(items[-1])]
            if len(cand) == 1:
                done.setdefault(f, {})[items[-1]] = cand[0]
                c["competencies"] = {**c["competencies"], f: list(dict.fromkeys(items[:-1] + cand))}
    return {f: dict(sorted(v.items())) for f, v in done.items()}


FIELDS = ("name", "program", "dept_ids", "grade", "kind", "exchange", "credits", "semester", "offered_semesters",
          "theory_hours", "practice_hours", "ncs", "remote", "competencies", "description", "name_en")


def build(school: str, parsed: list[tuple[int, list[dict]]], intro: dict, units: dict,
          aliases: dict, limits: dict | None = None, extra: dict | None = None) -> tuple[dict, dict]:
    """(학년도, 과목[])들 → {years: {학년도: 과목[]}} + 보고서. 같은 학년도 안은 합치고 뒤 원본(변경 안내)이 이긴다.
    limits(data/dict/mjc_liberal_limits.json, C43) — 과목마다 excluded(다른 과정 학생만 듣는 것) · note(안내 문구),
    원본 표 오류 바로잡기 credits(학점) · name(해마다 표기가 달라 두 과목이 되는 것을 한 이름으로).
    제한 파일의 과목명이 표 어디에도 없으면 ValueError.
    extra(data/dict/mjc_liberal_timetable.json) — 교양표가 없는 학년도에 교양 시간표로만 확인되는 공통 교양. 그 학년도 표에 있으면 표가 이긴다."""
    rules = {course_slug(n): v for n, v in ((limits or {}).get("courses") or {}).items()}
    hit: dict[str, str] = {}                 # 제한 파일 과목 slug → 표에 적힌 이름
    years: dict[int, dict] = {}
    unmatched: dict[str, list[str]] = {}
    excluded_programs, excluded = set(units.get("excluded_programs", [])), 0     # 계약학과 — 서비스 밖(mjc_units.json)
    for year, courses in parsed:
        bucket = years.setdefault(year, {})
        for c in courses:
            if c["program"] in excluded_programs:
                excluded += 1
                continue
            dept_ids = None
            if c["dept"] is not None:
                dept_ids = resolve_depts(school, c["program"], c.get("dept_raw", c["dept"]), units, aliases)
                if dept_ids is None:
                    unmatched.setdefault(c["dept"], []).append(c["name"])
                    continue
            rule = rules.get(course_slug(c["name"])) or {}
            if rule:
                hit[course_slug(c["name"])] = c["name"]
                c = {**c, "name": rule.get("name", c["name"]), "credits": rule.get("credits", c["credits"])}
            slug = course_slug(c["name"])
            desc = intro.get(slug) or {}
            bucket[(c["program"], tuple(dept_ids or ()), slug)] = {
                **{k: c.get(k) for k in FIELDS}, "dept_ids": dept_ids,
                "description": desc.get("description"), "name_en": desc.get("name_en"),
                "excluded": bool(rule.get("exclude")), "note": rule.get("note")}
    timetable_only: dict[str, list[str]] = {}
    for y, courses in sorted(((extra or {}).get("years") or {}).items()):
        bucket = years.setdefault(int(y), {})
        for c in courses:
            key = ("regular", (), course_slug(c["name"]))
            if key in bucket:
                continue
            sems = c.get("offered_semesters") or []
            bucket[key] = {**dict.fromkeys(FIELDS), "name": c["name"], "program": "regular", "dept_ids": None,
                           "kind": "교양과정", "exchange": False, "credits": c.get("credits"),
                           "semester": sems[0] if sems else None, "offered_semesters": sems, "ncs": False,
                           "remote": bool(c.get("remote")), "competencies": {}, "description": None, "name_en": None,
                           "excluded": False, "note": c.get("note")}
            timetable_only.setdefault(str(y), []).append(c["name"])
    completed = complete_clipped([c for b in years.values() for c in b.values()])
    used = {course_slug(c["name"]) for b in years.values() for c in b.values()}
    if missing := sorted(set(rules) - set(hit)):
        raise ValueError(f"제한 파일의 과목이 교양표에 없다: {missing}")
    marked = {c["name"]: c for b in years.values() for c in b.values()
              if c["excluded"] or (c["note"] and (rules.get(course_slug(c["name"])) or {}).get("note"))}
    with_desc = {s for s in used if s in intro}
    report = {
        "years": {str(y): {"common": sum(1 for c in b.values() if c["program"] == "regular" and not c["dept_ids"]),
                           "dept": sum(1 for c in b.values() if c["dept_ids"]),
                           "advanced": sum(1 for c in b.values() if c["program"] == "advanced" and not c["dept_ids"])}
                  for y, b in sorted(years.items())},
        "unmatched_depts": {k: sorted(set(v)) for k, v in sorted(unmatched.items())},
        "excluded_rows": excluded,
        "descriptions": {"courses_with": len(with_desc), "courses_without": len(used - with_desc),
                         "unused": sorted(v["name"] for s, v in intro.items() if s not in used)},
        "competencies_completed": completed,
        "non_ncs_basic_skills": sorted({s for b in years.values() for c in b.values()
                                        for s in c["competencies"].get("basic_skills", []) if s not in NCS_BASIC}),
        "limits": {"excluded": sorted(n for n, c in marked.items() if c["excluded"]),
                   "noted": sorted(n for n, c in marked.items() if c["note"]),
                   "credits": sorted(hit[s] for s, v in rules.items() if "credits" in v),
                   "renamed": sorted(f"{hit[s]} → {v['name']}" for s, v in rules.items() if "name" in v)},
        "timetable_only": {y: sorted(v) for y, v in timetable_only.items()},
    }
    data = {"school_id": school, "years": {
        str(y): sorted(b.values(), key=lambda c: (c["program"], c["dept_ids"] or [], c["grade"] or 0, c["name"]))
        for y, b in sorted(years.items())}}
    return data, report


def assign(data: dict, cur: dict) -> tuple[list[dict], list[str]]:
    """교육과정 JSON 하나(학과 · 과정 · 입학년도) → 넣을 교양 과목 행 + 같은 이름이 이미 있어 뺀 과목명.

    - 공통 교양: 재학 중(입학년도 ~ 입학년도 + 학년 수 - 1)에 열린 학년도의 것. 여러 해면 가장 늦은 해 값. 학기 미정
    - 학과 교양: 그 학년도에 그 학년 = 이 입학년도(학년도 - 학년 + 1)인 것. 그 학년 · 학기에 둔다
    - 학년 수 = 수업연한과 이 교육과정 최대 학년 중 큰 값(C31)
    - 학점교류(다른 대학 개설) · excluded(다른 과정 학생만 듣는 것)는 넣지 않는다. 넣는 행에 liberal {mandatory, remote, note} (C43)
    """
    entry = cur["entry_year"]
    n = max(cur.get("years") or 0, max((co.get("year") or 0 for co in cur["courses"]), default=0)) or 1
    have = {course_slug(co["name"]) for co in cur["courses"]}
    chosen: dict[str, tuple[bool, int, dict]] = {}
    for y, courses in data["years"].items():
        y = int(y)
        for c in courses:
            if c["program"] != cur["program"] or c.get("exchange") or c.get("excluded"):
                continue
            if c["dept_ids"]:
                g = c["grade"]
                if cur["dept_id"] not in c["dept_ids"] or g is None or g > n or y - g + 1 != entry:
                    continue
            elif not entry <= y <= entry + n - 1:
                continue
            slug, rank = course_slug(c["name"]), (bool(c["dept_ids"]), y)
            if slug not in chosen or rank > chosen[slug][:2]:
                chosen[slug] = (*rank, c)
    rows, skipped = [], []
    for slug, (in_dept, _, c) in chosen.items():
        if slug in have:
            skipped.append(c["name"])
            continue
        rows.append({
            "course_id": f"{cur['dept_id']}-{slug}", "name": c["name"],
            "year": c["grade"] if in_dept else None, "semester": c["semester"] if in_dept else None,
            "session": None, "offered_semesters": c["offered_semesters"], "credits": c["credits"],
            "category": "교양", "teaching": False, "theory_hours": c["theory_hours"],
            "practice_hours": c["practice_hours"], "ncs": c["ncs"], "field_based": False, "talent_type": None,
            "description": c.get("description"), "competencies": c.get("competencies") or {},
            "liberal": {"mandatory": c.get("kind") == "교양필수", "remote": bool(c.get("remote")), "note": c.get("note")},
        })
    rows.sort(key=lambda r: (r["year"] or 99, r["semester"] or 0, r["name"]))
    return rows, sorted(skipped)


def assign_open(data: dict, cur: dict) -> list[dict]:
    """통합전공교과(과목코드 T — 학과 교과과정표 · 교양표에 없는 개설 과목, data/dict/mjc_open_courses.json).
    일반 과정 교육과정에, 재학 중 열린 학년도의 것을 일반선택 · 학기 미정으로. 졸업학점 인정 구분은 자료에 없어 판정에 쓰지 않는다."""
    if cur["program"] != "regular":
        return []
    entry = cur["entry_year"]
    n = max(cur.get("years") or 0, max((co.get("year") or 0 for co in cur["courses"]), default=0)) or 1
    have = {course_slug(co["name"]) for co in cur["courses"]}
    chosen: dict[str, dict] = {}
    for y in sorted(data["years"], key=int):
        if entry <= int(y) <= entry + n - 1:
            chosen.update({course_slug(c["name"]): c for c in data["years"][y]})
    def wanted(slug: str, c: dict) -> bool:
        if c.get("dept_ids") and cur["dept_id"] not in c["dept_ids"]:      # 학과 전용 — 그 학과 교육과정에만
            return False
        return slug not in have and not any(course_slug(n) in have for n in c.get("same_as", []))   # 이름만 바뀐 같은 과목

    return sorted(({"course_id": f"{cur['dept_id']}-{slug}", "name": c["name"], "year": None, "semester": None,
                    "offered_semesters": c.get("offered_semesters", []), "credits": c["credits"], "category": "일반선택"}
                   for slug, c in chosen.items() if wanted(slug, c)), key=lambda r: r["name"])
