"""명지 교과과정표 원본(PDF) → 교육과정 JSON (입학년도·과정별 버전).

출력 단위 = (입학년도, 과정, 학과) 하나 = DB `curricula` 한 행.
학과 코드는 data/schools/mjc_units.json(사람이 관리)에서 찾고, 없으면 이름으로 만들고 표시한다.
"""

from pipeline.curriculum import parse_pdf
from pipeline.ids import assign_course_ids
from pipeline.normalize import norm

PREFIX = {"regular": "", "advanced": "adv-", "contract": "con-"}
DEPT_FIELDS = ("dept_name", "years")


def dept_id_for(school: str, program: str, unit: str, units: dict) -> tuple[str, bool]:
    target = norm(unit)
    slug = next((s for s, names in units.get(program, {}).items() if target in map(norm, names)), None)
    return f"{school}-{PREFIX[program]}{slug or norm(unit)}", slug is not None


def build_curriculum(school: str, entry: dict, pdf_path, units: dict) -> tuple[dict, list[str]]:
    courses, issues = parse_pdf(pdf_path)
    dept_name = next((c["dept_name"] for c in courses if c.get("dept_name")), entry["unit"])
    years = next((c["years"] for c in courses if c.get("years")), None)
    dept_id, mapped = dept_id_for(school, entry["program"], entry["unit"], units)
    if not mapped:
        issues.append(f"unit not in mjc_units.json: {entry['program']}/{entry['unit']}")
    for c in courses:
        for f in DEPT_FIELDS:
            c.pop(f, None)
    return {
        "school_id": school,
        "dept_id": dept_id,
        "dept_name": dept_name,
        "program": entry["program"],
        "entry_year": entry["year"],
        "years": years,
        "source": {k: entry.get(k) for k in ("title", "data_idx", "file", "sha256")},
        "courses": assign_course_ids(dept_id, courses),
    }, issues
