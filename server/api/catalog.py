"""/depts — 학과 · 직무 · 학기별 로드맵 (명세 catalog 태그, 계획서 BE-06). 모두 로그인 필요 · 세션 학교만."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from server.core.deps import approved_user, get_db
from server.db.models import User
from server.services.catalog import get_dept_or_404, list_depts, resolve_curriculum
from server.services.jobs import list_jobs
from server.services.roadmap import build_roadmap

router = APIRouter(prefix="/depts", tags=["catalog"])


@router.get("", operation_id="listDepts")
def depts(program: Literal["regular", "advanced", "contract"] | None = None,
          user: User = Depends(approved_user), db: Session = Depends(get_db)) -> dict:
    return {"items": list_depts(db, user.school_id, program)}


@router.get("/{dept_id}/jobs", operation_id="listDeptJobs")
def dept_jobs(dept_id: str, entry_year: int | None = None,
              user: User = Depends(approved_user), db: Session = Depends(get_db)) -> dict:
    dept = get_dept_or_404(db, user, dept_id)
    cur = resolve_curriculum(db, dept, entry_year, user)
    return {"dept_id": dept.dept_id, "entry_year": cur.entry_year, "items": list_jobs(db, cur)}


@router.get("/{dept_id}/roadmap", operation_id="getRoadmap")
def roadmap(dept_id: str, entry_year: int | None = None, job: str | None = Query(default=None, max_length=200),
            user: User = Depends(approved_user), db: Session = Depends(get_db)) -> dict:
    dept = get_dept_or_404(db, user, dept_id)
    cur = resolve_curriculum(db, dept, entry_year, user)
    return build_roadmap(db, dept, cur, job, user)
