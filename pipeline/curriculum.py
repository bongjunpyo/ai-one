"""교과과정표 표 → 과목 목록. 열 이름으로 읽는다(결정론, LLM 없음).

헤더는 2행이다(1행 대분류, 2행 하위 열 `NCS기반` 등). 두 행을 합쳐 열 이름을 정한다.
읽지 못한 값은 추측하지 않고 None + issues 로 남긴다.
"""

import re

COLUMNS = {
    "dept_name": ("학과명",),
    "years": ("수업연한",),
    "credits": ("편성학점", "학점"),
    "year": ("편성학년", "학년"),
    "semester": ("편성학기", "학기"),
    "theory_hours": ("이론시간", "이론"),
    "practice_hours": ("실습시간", "실습"),
    "name": ("교과목명",),
    "category": ("이수구분",),
    "talent_type": ("비고",),
    "ncs": ("NCS기반",),
    "field_based": ("현장중심", "현장중심교과"),
}
REQUIRED = ("name", "year", "semester", "credits", "category")
CATEGORY = {"전공과정": "전공", "통합전공": "전공", "전공": "전공", "교양과정": "교양", "교양": "교양",
            "일반선택": "일반선택", "전공(교직)과정": "전공", "교직(전공)과정": "전공", "교직과정": "교직"}
SESSION = {"하계": ("summer", 1), "동계": ("winter", 2)}  # 계절학기 → 붙는 정규 학기
MARKS = {"■", "○", "●", "◎", "O", "o", "V", "v", "√"}


def _clean(cell) -> str:
    return " ".join(str(cell).split()) if cell else ""


def _header_map(h1: list, h2: list) -> dict[str, int]:
    found: dict[str, int] = {}
    for i in range(max(len(h1), len(h2))):
        for row in (h1, h2):
            label = _clean(row[i] if i < len(row) else None).replace(" ", "")
            for field, names in COLUMNS.items():
                if field not in found and label in names:
                    found[field] = i
    return found


def _int(s: str) -> int | None:
    m = re.search(r"\d+", s)
    return int(m.group()) if m else None


def _label(s: str) -> str | None:
    # PDF 줄바꿈 흔적: `시스템관리· 운용엔지니어` → `시스템관리·운용엔지니어`
    s = re.sub(r"·\s+", "·", s)
    return re.sub(r"(?<=[가-힣])\s+(?=[가-힣])", "", s) or None


def _semester(raw: str) -> tuple[int | None, str | None, list[int]]:
    """`1학기` · `1학기(하계)` · `하계` · `1,2학기` → (배치 학기, 계절학기, 개설 학기[]). 못 읽으면 None."""
    s = raw.replace(" ", "")
    nums = sorted({int(n) for n in re.findall(r"[12](?=학기|[,/]|$)", s)})
    session = next((v for k, v in SESSION.items() if k in s), None)
    if not nums and session:
        nums = [session[1]]
    if not nums or re.sub(r"[12]|학기|[,/()]|하계|동계", "", s):
        return None, None, []
    return nums[0], session[0] if session else None, nums


def parse_rows(rows: list[list], cols: dict[str, int] | None = None) -> tuple[list[dict], list[str]]:
    """표 행 → (과목[], 이슈[]). `cols`를 주면 헤더 없는 이어지는 표(다음 페이지)로 읽는다."""
    issues: list[str] = []
    start = 0
    if cols is None:
        for i in range(len(rows) - 1):
            m = _header_map(rows[i], rows[i + 1])
            if all(f in m for f in REQUIRED):
                cols, start = m, i + 2
                break
        else:
            return [], ["header not found"]
    courses = []
    for row in rows[start:]:
        cell = {f: _clean(row[i]) if i < len(row) else "" for f, i in cols.items()}
        if not cell["name"] or cell["name"] == "교과목명":
            continue
        semester, session, offered = _semester(cell["semester"])
        category_raw = cell["category"].replace(" ", "")
        c = {
            "name": cell["name"],
            "year": _int(cell["year"]),
            "semester": semester,
            "session": session,
            "offered_semesters": offered,
            "credits": _int(cell["credits"]),
            "category": CATEGORY.get(category_raw),
            "teaching": "교직" in category_raw,
            "theory_hours": _int(cell.get("theory_hours", "")),
            "practice_hours": _int(cell.get("practice_hours", "")),
            "ncs": cell.get("ncs", "") in MARKS,
            "field_based": cell.get("field_based", "") in MARKS,
            "talent_type": _label(cell.get("talent_type", "")),
            "dept_name": cell.get("dept_name") or None,
            "years": _int(cell.get("years", "")),
        }
        for f in ("year", "semester", "credits", "category"):
            if c[f] is None:
                issues.append(f"{f} unreadable: {c['name']} ({cell[f]!r})")
        courses.append(c)
    return courses, issues


def parse_pdf(path) -> tuple[list[dict], list[str]]:
    """PDF 전체 페이지의 표를 읽는다. 다음 페이지로 이어지는 표(헤더 없음)는 앞 표의 열 구성을 쓴다."""
    import pdfplumber

    courses, issues, cols = [], [], None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                found, iss = parse_rows(table)
                if iss == ["header not found"] and cols is not None:
                    found, iss = parse_rows(table, cols)
                elif found or iss != ["header not found"]:
                    cols = _detect_cols(table)
                courses += found
                issues += [i for i in iss if i != "header not found"]
    if not courses:
        issues.append("no courses found")
    return courses, issues


def _detect_cols(rows: list[list]) -> dict[str, int] | None:
    for i in range(len(rows) - 1):
        m = _header_map(rows[i], rows[i + 1])
        if all(f in m for f in REQUIRED):
            return m
    return None
