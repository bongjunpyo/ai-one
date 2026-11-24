"""학기별 로드맵 · 과목 → 자격 시험과목 연결 (계획서 BE-06 · 명세 Roadmap · 결정 A3 · C13).

links_for_courses는 BE-07(자격증 카드 관련도) · BE-10(포트폴리오)도 쓴다.
"""

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import (Certification, Course, CourseExamSubjectLink, Curriculum, Department, ExamSubject,
                              User, UserCourse)
from server.services.catalog import dept_out, dept_top_years, grade_count
from server.services.jobs import find_job, job_key

PHASE_ORDER = {"written": 0, "practical": 1, "section": 2, "required_course": 3}   # 필기 → 실기 → 과목별 → 이수형
CATEGORY_ORDER = {"전공": 0, "교양": 1, "일반선택": 2, "교직": 3}


def _liberal_group(c: Course) -> int:
    """교양 안 순서 (C43) — 교양필수 → 대면 → 원격 → 교양표에 없는 교양."""
    if c.category != "교양":
        return 0
    if not c.liberal:
        return 3
    return 0 if c.liberal.get("mandatory") else 2 if c.liberal.get("remote") else 1


def links_for_courses(db: Session, course_ids: list[str]) -> dict[str, list[dict]]:
    """course_id → 명세 CourseHelp 목록. 정렬: 자격 이름 → 필기·실기·과목별·이수형 → 시험과목 순서."""
    if not course_ids:
        return {}
    phase = case(PHASE_ORDER, value=ExamSubject.phase, else_=9)
    rows = db.execute(
        select(CourseExamSubjectLink.course_id, Certification.cert_id, Certification.name, ExamSubject.phase,
               ExamSubject.name, CourseExamSubjectLink.strength, CourseExamSubjectLink.confidence)
        .join(ExamSubject, ExamSubject.subject_id == CourseExamSubjectLink.subject_id)
        .join(Certification, Certification.cert_id == ExamSubject.cert_id)
        .where(CourseExamSubjectLink.course_id.in_(course_ids))
        .order_by(CourseExamSubjectLink.course_id, Certification.name, phase, ExamSubject.ord)
    ).all()
    out: dict[str, list[dict]] = {}
    for course_id, cert_id, cert_name, ph, subject, strength, confidence in rows:
        out.setdefault(course_id, []).append({"cert_id": cert_id, "cert_name": cert_name, "phase": ph,
                                              "subject_name": subject, "strength": strength, "confidence": confidence})
    return out


def _course_out(c: Course, key: str | None, helps: list[dict], my_status: str | None) -> dict:
    return {"course_id": c.course_id, "name": c.name, "credits": c.credits, "category": c.category,
            "session": c.session, "offered_semesters": list(c.offered_semesters or []), "liberal": c.liberal,
            "theory_hours": c.theory_hours, "practice_hours": c.practice_hours,
            "ncs": c.ncs, "field_based": c.field_based, "talent_type": c.talent_type,
            "job_match": key is not None and job_key(c.talent_type or "") == key,
            "description": c.description, "my_status": my_status, "helps": helps}


def build_roadmap(db: Session, dept: Department, curriculum: Curriculum, job: str | None, user: User | None) -> dict:
    """명세 Roadmap. job이 이 교육과정 직무 목록에 없으면 400 INVALID_JOB."""
    job_obj = find_job(db, curriculum, job) if job else None
    if job and job_obj is None:
        raise ApiError(400, "INVALID_JOB", "이 학과에 없는 직무예요.")
    key = job_obj["job_key"] if job_obj else None

    courses = list(db.scalars(select(Course).where(Course.curriculum_id == curriculum.curriculum_id)))
    courses.sort(key=lambda c: (CATEGORY_ORDER.get(c.category or "", 9), _liberal_group(c), c.name))
    helps = links_for_courses(db, [c.course_id for c in courses])
    mine: dict[str, str] = {}
    if user is not None and user.dept_id == dept.dept_id:
        mine = {cid: st for cid, st in db.execute(select(UserCourse.course_id, UserCourse.status)
                                                  .where(UserCourse.user_id == user.user_id))}

    # 학기 범위 = 수업연한과 이 교육과정 최대 학년 중 큰 값 (2024 드론정보 3학년 과목, errata 10-26 · C31)
    max_year = grade_count(dept.years, max((c.year or 0 for c in courses), default=0))
    terms = {(y, s): {"term": f"{y}-{s}", "year": y, "semester": s, "credits": 0, "job_credits": 0, "courses": []}
             for y in range(1, max_year + 1) for s in (1, 2)}
    unscheduled = []
    for c in courses:
        out = _course_out(c, key, helps.get(c.course_id, []), mine.get(c.course_id))
        t = terms.get((c.year, c.semester)) if c.year and c.semester else None
        if t is None:
            unscheduled.append(out)
            continue
        t["courses"].append(out)
        t["credits"] += c.credits or 0
        if out["job_match"]:
            t["job_credits"] += c.credits or 0

    tops = dept_top_years(db, dept.dept_id)
    return {
        "dept": dept_out(dept, tops),
        "entry_year": curriculum.entry_year,
        "available_entry_years": list(tops),
        "job": job_obj,
        "terms": list(terms.values()),
        "unscheduled": unscheduled,
        "data_as_of": {"curriculum_title": (curriculum.source or {}).get("title", "")},
    }
