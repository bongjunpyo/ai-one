"""자격증 — 학과 카드 · 상세 · 응시 요건 · 단계 · 검색 (계획서 BE-07 · 명세 CertCard · CertDetail · A6 · B1 · C19 · C24).

응시 요건은 판정이 아니라 안내다(B1): DB 표 grade_eligibility를 그대로 읽고 코드 상수는 두지 않는다.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from pipeline.normalize import norm
from server.core.errors import ApiError
from server.db.models import (Certification, CertAlias, Course, CourseExamSubjectLink, Curriculum, Department,
                              DeptProfileCert, ExamSubject, GradeEligibility, User, UserCert)
from server.services.jobs import job_key
from server.services.roadmap import PHASE_ORDER, links_for_courses
from server.services.rounds import next_round, round_out, rounds_for_cert

GRADE_ORDER = {"기능사": 0, "산업기사": 1, "기사": 2, "기능장": 3, "기술사": 4}
NO_PROFILE_NOTE = "학과 소개 페이지가 없어 안내 자격이 없어요"
SEARCH_LIMIT = 20


def cert_or_404(db: Session, cert_id: str) -> Certification:
    cert = db.get(Certification, cert_id)
    if cert is None:
        raise ApiError(404, "NOT_FOUND", "찾을 수 없습니다.")
    return cert


def _is_qnet(cert: Certification) -> bool:
    return cert.source.startswith("qnet")


def eligibility_for(db: Session, cert: Certification) -> dict:
    """명세 Eligibility. 요약이 없는 등급은 상황별 대체 문구(jp 10-27 ④)."""
    row = db.get(GradeEligibility, cert.grade) if cert.grade else None
    if row is not None and row.summary:
        summary = row.summary
    elif row is not None and row.paths:                      # 기술사 · 기능장: 경로 원문만 있다
        summary = "아래 Q-Net 응시 경로 원문을 확인하세요"
    elif row is not None or _is_qnet(cert):                  # 서비스 등급 · 등급 행이 없는 Q-Net 종목
        summary = "종목별로 다름 — Q-Net 안내 참고"
    else:
        summary = "발급기관 안내를 확인하세요"
    if row is not None:
        source = f"{row.source_url} (확인 {row.checked_at.isoformat()})"
    else:
        source = "Q-Net 응시자격별 안내" if _is_qnet(cert) else (cert.issuer or "발급기관 안내")
    return {"summary": summary,
            "paths": [{"label": p["label"], "kind": p["kind"], "judgeable": p["judgeable"]} for p in (row.paths if row else [])],
            "definitions": [{"term": d.get("term"), "text": d["text"]} for d in (row.definitions if row else [])],
            "related_depts_text": cert.related_depts, "judged": False, "source": source}


def ladder_for(db: Session, cert: Certification) -> list[dict]:
    """같은 직무 자격 단계(ladder_key), 낮은 등급부터 · 자신 포함. 단계가 하나뿐이면 []."""
    if not cert.ladder_key:
        return []
    steps = [c for c in db.scalars(select(Certification).where(Certification.ladder_key == cert.ladder_key)) if c.grade]
    if len(steps) < 2:
        return []
    steps.sort(key=lambda c: (GRADE_ORDER.get(c.grade or "", 9), c.name))
    return [{"grade": c.grade, "cert_id": c.cert_id, "name": c.name} for c in steps]


def _has_detail(db: Session, cert: Certification, rounds: list) -> bool:
    """시험과목 또는 회차가 있으면 true."""
    has_subject = db.scalar(select(ExamSubject.subject_id).where(ExamSubject.cert_id == cert.cert_id).limit(1))
    return has_subject is not None or bool(rounds)


def _gisa_of(db: Session, cert: Certification | None) -> Certification | None:
    """같은 사다리(ladder_key)의 기사. 산업기사가 아니거나 사다리에 기사가 없으면 None."""
    if cert is None or cert.grade != "산업기사" or not cert.ladder_key:
        return None
    return db.scalar(select(Certification).where(Certification.ladder_key == cert.ladder_key,
                                                 Certification.grade == "기사"))


def _advanced_rows(db: Session, rows: list[tuple[str, Certification | None]]) -> list[tuple[str, Certification | None]]:
    """C37 — 전공심화 학과: 산업기사를 같은 사다리의 기사로(원문 표기도 기사 이름). 기사가 이미 목록에 있으면 산업기사만 빠진다."""
    listed = {c.cert_id for _, c in rows if c is not None}
    out = []
    for raw, cert in rows:
        gisa = _gisa_of(db, cert)
        if gisa is None:
            out.append((raw, cert))
        elif gisa.cert_id not in listed:
            listed.add(gisa.cert_id)
            out.append((gisa.name, gisa))
    return out


def dept_cert_cards(db: Session, dept: Department, curriculum: Curriculum, key: str | None, user: User | None,
                    today: date) -> tuple[list[dict], str | None]:
    """명세 CertCard 목록 + note. 학과 소개 페이지가 안내한 자격 전부(A6), (원문, cert_id) 중복은 하나로.
    전공심화 학과는 산업기사 대신 같은 사다리의 기사(C37)."""
    if dept.profile_code is None:
        return [], NO_PROFILE_NOTE
    profile = db.scalars(select(DeptProfileCert).where(DeptProfileCert.school_id == dept.school_id,
                                                       DeptProfileCert.code == dept.profile_code)
                         .order_by(DeptProfileCert.ord))
    courses = list(db.scalars(select(Course).where(Course.curriculum_id == curriculum.curriculum_id)))
    helps = links_for_courses(db, [c.course_id for c in courses])
    job_courses = {c.course_id for c in courses if key is not None and job_key(c.talent_type or "") == key}
    mine: dict[str, str] = {}
    if user is not None:
        mine = dict(db.execute(select(UserCert.cert_id, UserCert.status).where(UserCert.user_id == user.user_id)).all())

    rows = [(p.raw, db.get(Certification, p.cert_id) if p.cert_id else None) for p in profile]
    if dept.program == "advanced":
        rows = _advanced_rows(db, rows)

    items, seen = [], set()
    for raw, cert in rows:
        cert_id = cert.cert_id if cert else None
        if (raw, cert_id) in seen:
            continue
        seen.add((raw, cert_id))
        subjects, linked = set(), set()
        if cert is not None:
            for course_id, hs in helps.items():
                for h in hs:
                    if h["cert_id"] == cert.cert_id:
                        subjects.add((h["phase"], h["subject_name"]))
                        linked.add(course_id)
        rounds = rounds_for_cert(db, cert, None, False, today) if cert else []
        items.append({
            "cert_id": cert_id, "raw_name": raw, "name": cert.name if cert else raw,
            "grade": cert.grade if cert else None, "kind": cert.kind if cert else None,
            "source": cert.source if cert else None,
            "has_detail": cert is not None and _has_detail(db, cert, rounds),
            "relevance": {"linked_subjects": len(subjects), "linked_courses": len(linked),
                          "job_linked_courses": len(linked & job_courses)},
            "next_round": next_round(rounds, today, mine.get(cert_id or "") == "written_passed") if cert else None,
        })

    def order(c: dict):        # A6: (job이면 job 연결 ↓) → 연결 과목 ↓ → 상세 있음 먼저 → 이름
        r = c["relevance"]
        return (-r["job_linked_courses"] if key else 0, -r["linked_courses"], not c["has_detail"], c["name"])

    return sorted(items, key=order), None


def _subjects(db: Session, cert: Certification, curriculum: Curriculum | None, key: str | None) -> dict:
    subs = sorted(db.scalars(select(ExamSubject).where(ExamSubject.cert_id == cert.cert_id)),
                  key=lambda s: (PHASE_ORDER.get(s.phase, 9), s.ord))
    by_subject: dict[int, list[dict]] = {}
    if curriculum is not None and subs:
        rows = db.execute(
            select(CourseExamSubjectLink.subject_id, Course, CourseExamSubjectLink.strength,
                   CourseExamSubjectLink.confidence)
            .join(Course, Course.course_id == CourseExamSubjectLink.course_id)
            .where(CourseExamSubjectLink.subject_id.in_([s.subject_id for s in subs]),
                   Course.curriculum_id == curriculum.curriculum_id)
        ).all()
        for sid, c, strength, confidence in sorted(rows, key=lambda r: (r[1].year or 9, r[1].semester or 9, r[1].name)):
            by_subject.setdefault(sid, []).append({
                "course_id": c.course_id, "name": c.name, "year": c.year, "semester": c.semester,
                "strength": strength, "confidence": confidence,
                "job_match": key is not None and job_key(c.talent_type or "") == key})
    out: dict[str, list] = {"written": [], "practical": [], "other": []}
    for s in subs:
        bucket = s.phase if s.phase in ("written", "practical") else "other"
        out[bucket].append({"subject_id": s.subject_id, "ord": s.ord, "name": s.name,
                            "linked_courses": by_subject.get(s.subject_id, [])})
    return out


def cert_detail(db: Session, cert: Certification, curriculum: Curriculum | None, key: str | None,
                year: int | None, today: date) -> dict:
    """명세 CertDetail. curriculum이 없으면(비로그인 · dept_id 없음) linked_courses는 빈 배열.
    회차는 year가 없으면 올해 + 내년."""
    years = [year] if year is not None else [today.year, today.year + 1]
    rounds = rounds_for_cert(db, cert, years, False, today)
    schedule_years = sorted({r.impl_year for r in rounds})
    note = None
    if year is None and rounds and today.year + 1 not in schedule_years and _is_qnet(cert):
        note = f"{today.year + 1}년 일정은 Q-Net 공고 전"
    aliases = sorted(db.scalars(select(CertAlias.alias_norm).where(CertAlias.cert_id == cert.cert_id)))
    return {"cert_id": cert.cert_id, "name": cert.name, "grade": cert.grade, "kind": cert.kind,
            "source": cert.source, "issuer": cert.issuer, "issuer_checked": cert.issuer_checked,
            "aliases": aliases, "ladder": ladder_for(db, cert), "eligibility": eligibility_for(db, cert),
            "subjects": _subjects(db, cert, curriculum, key),
            "rounds": [round_out(r, today) for r in rounds],
            "data_as_of": {"schedule_years": schedule_years, "note": note}}


def cert_brief(c: Certification) -> dict:
    return {"cert_id": c.cert_id, "name": c.name, "grade": c.grade, "kind": c.kind, "source": c.source}


def search_certs(db: Session, q: str) -> list[dict]:
    """이름 · 별칭(cert_aliases)을 pipeline 정규화(공백 · 가운뎃점 제거, 소문자)로 부분 일치.
    앞글자 일치 먼저 → 이름, 최대 20. 자격 수가 수백 개라 메모리에서 거른다."""
    n = norm(q)
    if not n:
        return []
    names: dict[str, list[str]] = {}
    for alias, cert_id in db.execute(select(CertAlias.alias_norm, CertAlias.cert_id)):
        names.setdefault(cert_id, []).append(alias)
    hits = []
    for c in db.scalars(select(Certification)):
        keys = [norm(c.name), *names.get(c.cert_id, [])]
        if any(n in k for k in keys):
            hits.append((not any(k.startswith(n) for k in keys), c.name, c))
    hits.sort(key=lambda h: (h[0], h[1]))
    return [cert_brief(c) for _, _, c in hits[:SEARCH_LIMIT]]
