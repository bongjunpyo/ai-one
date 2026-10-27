"""자격증 — 학과 카드 · 검색 · 상세 · 회차 (명세 catalog 태그, 계획서 BE-07).

학과 카드는 로그인 필요(학교 자료). 검색 · 상세 · 회차는 로그인 없이도 된다(C24 공통 자료) —
비로그인이면 상세의 dept_id · entry_year · job을 무시하고, 로그인했으면 dept_id는 세션 학교 학과여야 한다(아니면 404).
"""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from server.core.deps import current_user, get_db, optional_user, today_dep
from server.core.errors import ApiError
from server.db.models import Certification, User
from server.services.catalog import get_dept_or_404, resolve_curriculum
from server.services.certs import cert_detail, dept_cert_cards, search_certs
from server.services.jobs import find_job
from server.services.rounds import round_out, rounds_for_cert

router = APIRouter(tags=["catalog"])


def _cert_or_404(db: Session, cert_id: str) -> Certification:
    cert = db.get(Certification, cert_id)
    if cert is None:
        raise ApiError(404, "NOT_FOUND", "찾을 수 없습니다.")
    return cert


@router.get("/depts/{dept_id}/certs", operation_id="listDeptCerts")
def dept_certs(dept_id: str, entry_year: int | None = None, job: str | None = Query(default=None, max_length=200),
               user: User = Depends(current_user), db: Session = Depends(get_db),
               today: date = Depends(today_dep)) -> dict:
    dept = get_dept_or_404(db, user, dept_id)
    cur = resolve_curriculum(db, dept, entry_year, user)
    job_obj = find_job(db, cur, job) if job else None
    if job and job_obj is None:
        raise ApiError(400, "INVALID_JOB", "이 학과에 없는 직무예요.")
    items, note = dept_cert_cards(db, dept, cur, job_obj["job_key"] if job_obj else None, user, today)
    return {"dept_id": dept.dept_id, "entry_year": cur.entry_year, "job": job_obj, "note": note, "items": items}


@router.get("/certs", operation_id="searchCerts")
def certs_search(q: str = Query(min_length=1, max_length=50), db: Session = Depends(get_db)) -> dict:
    return {"items": search_certs(db, q)}


@router.get("/certs/{cert_id}", operation_id="getCert")
def cert(cert_id: str, dept_id: str | None = None, entry_year: int | None = None,
         job: str | None = Query(default=None, max_length=200), year: int | None = None,
         user: User | None = Depends(optional_user), db: Session = Depends(get_db),
         today: date = Depends(today_dep)) -> dict:
    c = _cert_or_404(db, cert_id)
    cur, key = None, None
    if user is not None and dept_id:
        dept = get_dept_or_404(db, user, dept_id)
        try:
            cur = resolve_curriculum(db, dept, entry_year, user)
        except ApiError:                                         # 명세 getCert에 400이 없다 → 연결 과목 없이
            cur = None
        job_obj = find_job(db, cur, job) if job and cur else None   # 모르는 직무도 400 대신 무시
        key = job_obj["job_key"] if job_obj else None
    return cert_detail(db, c, cur, key, year, today)


@router.get("/certs/{cert_id}/rounds", operation_id="listCertRounds")
def cert_rounds(cert_id: str, year: int | None = None, upcoming: bool = False, db: Session = Depends(get_db),
                today: date = Depends(today_dep)) -> dict:
    c = _cert_or_404(db, cert_id)
    rounds = rounds_for_cert(db, c, [year] if year is not None else None, upcoming, today)
    return {"cert_id": c.cert_id, "items": [round_out(r, today) for r in rounds]}
