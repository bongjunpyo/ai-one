"""명지 교과과정표 원본(PDF) → 교육과정 JSON (입학년도·과정별 버전).

출력 단위 = (입학년도, 과정, 학과) 하나 = DB `curricula` 한 행.
학과 코드는 data/schools/mjc_units.json(사람이 관리)에서 찾고, 없으면 이름으로 만들고 표시한다.
"""

from pipeline.curriculum import parse_pdf
from pipeline.ids import assign_course_ids, course_slug
from pipeline.normalize import norm

PREFIX = {"regular": "", "advanced": "adv-", "contract": "con-"}
DEPT_FIELDS = ("dept_name", "years")
FIXABLE = {"name", "credits"}      # 원본 표의 오기로 확인된 것만 — 학년 · 학기는 고치지 않는다


def dept_id_for(school: str, program: str, unit: str, units: dict) -> tuple[str, bool]:
    target = norm(unit)
    slug = next((s for s, names in units.get(program, {}).items() if target in map(norm, names)), None)
    return f"{school}-{PREFIX[program]}{slug or norm(unit)}", slug is not None


def apply_fixes(dept_id: str, entry_year: int, courses: list[dict], fixes: list[dict]) -> list[int]:
    """사람이 근거를 적어 둔 오기 바로잡기(data/dict/mjc_curriculum_fixes.json)를 이 교육과정 행에 적용한다.

    (학년, 학기, 과목명)이 정확히 한 행과 맞아야 한다 — 아니면 멈춘다(원본 표가 바뀐 것). 쓴 fix의 순번을 돌려준다.
    """
    used = []
    for i, f in enumerate(fixes):
        if (f["dept_id"], f["entry_year"]) != (dept_id, entry_year):
            continue
        label = f"{dept_id} {entry_year} {f['year']}-{f['semester']} {f['name']}"
        if not f["set"] or set(f["set"]) - FIXABLE:
            raise ValueError(f"고칠 수 없는 항목: {label} — {sorted(set(f['set']) - FIXABLE)}")
        hit = [c for c in courses if (c["year"], c["semester"]) == (f["year"], f["semester"])
               and course_slug(c["name"]) == course_slug(f["name"])]
        if len(hit) != 1:
            raise ValueError(f"바로잡을 행이 {len(hit)}개: {label} — mjc_curriculum_fixes.json 확인")
        hit[0].update(f["set"])
        used.append(i)
    return used


def build_curriculum(school: str, entry: dict, pdf_path, units: dict,
                     fixes: list[dict] | None = None) -> tuple[dict, list[str]]:
    courses, issues = parse_pdf(pdf_path)
    dept_name = next((c["dept_name"] for c in courses if c.get("dept_name")), entry["unit"])
    years = next((c["years"] for c in courses if c.get("years")), None)
    dept_id, mapped = dept_id_for(school, entry["program"], entry["unit"], units)
    if not mapped:
        issues.append(f"unit not in mjc_units.json: {entry['program']}/{entry['unit']}")
    for c in courses:
        for f in DEPT_FIELDS:
            c.pop(f, None)
    used = apply_fixes(dept_id, entry["year"], courses, fixes or [])
    cur = {
        "school_id": school,
        "dept_id": dept_id,
        "dept_name": dept_name,
        "program": entry["program"],
        "entry_year": entry["year"],
        "years": years,
        "source": {k: entry.get(k) for k in ("title", "data_idx", "file", "sha256")},
        "courses": assign_course_ids(dept_id, courses),
    }
    if used:      # 원본 PDF와 다른 값이라는 것을 파일에 남긴다
        cur["fixes"] = [{k: fixes[i][k] for k in ("year", "semester", "name", "set")} for i in used]
    return cur, issues
