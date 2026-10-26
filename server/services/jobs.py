"""직무 = 교과과정표 인재양성유형 (명세 결정 A2 · 계획서 BE-05).

목록은 그 교육과정 과목의 talent_type을 job_key(공백 제거)로 묶어 만들고,
학과 소개(dept_profiles.talent_types)에 같은 job_key가 있으면 표시 이름·NCS 직무·설명을 붙인다.
"""

import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.models import Course, Curriculum, Department, DeptProfile


def job_key(name: str) -> str:
    return "".join(unicodedata.normalize("NFKC", name).split())


def _profile_jobs(db: Session, dept: Department) -> dict[str, dict]:
    if dept.profile_code is None:
        return {}
    p = db.get(DeptProfile, (dept.school_id, dept.profile_code))
    out: dict[str, dict] = {}
    for t in (p.talent_types if p else []) or []:
        if isinstance(t, dict) and t.get("name"):
            out.setdefault(job_key(t["name"]), t)
    return out


def list_jobs(db: Session, curriculum: Curriculum) -> list[dict]:
    """명세 Job 목록 — 학점 합 내림차순 → 이름."""
    dept = db.get_one(Department, curriculum.dept_id)
    groups: dict[str, dict] = {}
    for talent, credits in db.execute(select(Course.talent_type, Course.credits)
                                      .where(Course.curriculum_id == curriculum.curriculum_id)):
        key = job_key(talent or "")
        if not key:
            continue
        g = groups.setdefault(key, {"raw": talent.strip(), "course_count": 0, "credits": 0})
        g["course_count"] += 1
        g["credits"] += credits or 0
    prof = _profile_jobs(db, dept)
    items = []
    for key, g in groups.items():
        p = prof.get(key, {})
        items.append({"job_key": key, "name": p.get("name") or g["raw"], "ncs_job": p.get("ncs_job") or None,
                      "description": p.get("description") or None,
                      "course_count": g["course_count"], "credits": g["credits"]})
    return sorted(items, key=lambda j: (-j["credits"], j["name"]))


def find_job(db: Session, curriculum: Curriculum, key: str | None) -> dict | None:
    if not key:
        return None
    k = job_key(key)
    return next((j for j in list_jobs(db, curriculum) if j["job_key"] == k), None)
