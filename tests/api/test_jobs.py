"""BE-05 직무 목록(인재양성유형) · 교육과정 고르기 (계획서 BE-05 표, 수치는 개발 DB와 확인)."""

import pytest
from sqlalchemy import select

from server.core.errors import ApiError
from server.db.models import Department
from server.services.catalog import resolve_curriculum
from server.services.jobs import job_key, list_jobs


def test_job_key_strips_spaces():
    assert job_key("시스템 응용 SW개발 엔지니어") == "시스템응용SW개발엔지니어"
    assert job_key(" 시스템　관리·운용\t엔지니어 ") == "시스템관리·운용엔지니어"
    assert job_key("ＳＷ개발") == "SW개발"                  # NFKC 전각 → 반각


def test_list_jobs_mjc_itc_2026(db):
    dept = db.get(Department, "mjc-itc")
    jobs = list_jobs(db, resolve_curriculum(db, dept, 2026, None))
    assert len(jobs) == 2
    first, second = jobs
    assert first["job_key"] == "시스템응용SW개발엔지니어"
    assert first["name"] == "시스템 응용 SW개발 엔지니어"            # 학과 소개 표기
    assert first["ncs_job"] == "응용소프트웨어 엔지니어링"
    assert (first["course_count"], first["credits"]) == (14, 42)
    assert second["job_key"] == "시스템관리·운용엔지니어"
    assert (second["course_count"], second["credits"]) == (12, 36)
    assert set(first) == {"job_key", "name", "ncs_job", "description", "course_count", "credits"}


def test_resolve_curriculum_nearest_lower(db):
    dept = db.get(Department, "mjc-itc")
    assert resolve_curriculum(db, dept, 2027, None).entry_year == 2026
    assert resolve_curriculum(db, dept, None, None).entry_year == 2026      # 없으면 최신
    with pytest.raises(ApiError) as e:
        resolve_curriculum(db, dept, 2023, None)
    assert e.value.status == 400 and e.value.code == "INVALID_ENTRY_YEAR"


def test_every_mjc_curriculum_lists_jobs(db):
    """명지 전 학과·연도에서 목록이 깨지지 않는다 (job_key 중복 없음 · 학점 내림차순)."""
    for dept in db.scalars(select(Department).where(Department.school_id == "mjc")):
        for y in (2024, 2025, 2026):
            try:
                jobs = list_jobs(db, resolve_curriculum(db, dept, y, None))
            except ApiError:
                continue
            keys = [j["job_key"] for j in jobs]
            assert len(keys) == len(set(keys)) and all(keys)
            assert [j["credits"] for j in jobs] == sorted((j["credits"] for j in jobs), reverse=True)
