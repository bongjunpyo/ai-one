"""시험 회차 — 날짜 범위 · 접수 상태 · 종목 회차 · 다음 회차 (계획서 BE-07 · 명세 Round · C19 · C29).

BE-08 캘린더도 rounds_for_cert · to_range를 쓴다.
"""

from datetime import date, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.models import Certification, ExamRound

Status = Literal["upcoming", "open", "closed"]


def _bounds(dr) -> tuple[date, date] | None:
    """DB daterange → (시작, 끝) 양 끝 포함. 비었거나 열린 범위면 None."""
    if dr is None or dr.isempty or dr.lower is None or dr.upper is None:
        return None
    start = dr.lower if dr.bounds[0] == "[" else dr.lower + timedelta(days=1)
    end = dr.upper if dr.bounds[1] == "]" else dr.upper - timedelta(days=1)
    return start, end


def to_range(dr) -> dict | None:
    """명세 DateRange — daterange [a, b) → {start: a, end: b-1일}."""
    b = _bounds(dr)
    return {"start": b[0].isoformat(), "end": b[1].isoformat()} if b else None


def _reg_windows(r) -> list[tuple[date, date]]:
    """접수 상태를 정하는 창: 필기 접수 + 빈자리 추가접수(C29). 필기가 없는 종목은 실기 접수."""
    regs = [r.written_reg, r.written_reg_extra] if _bounds(r.written_reg) else [r.practical_reg]
    return [b for b in map(_bounds, regs) if b]


def round_status(r, today: date) -> Status:
    """창 안이면 open, 아직 올 창이 있으면 upcoming(정기·추가 사이 포함), 다 지났거나 창이 없으면 closed."""
    ws = _reg_windows(r)
    if any(s <= today <= e for s, e in ws):
        return "open"
    return "upcoming" if any(today < s for s, _ in ws) else "closed"


def _exam_start(r) -> date:
    for dr in (r.written_exam, r.practical_exam, r.written_reg, r.practical_reg):
        if b := _bounds(dr):
            return b[0]
    return date.max


def _any_reg_left(r, today: date) -> bool:
    """⑤ upcoming 필터(jp 10-27): 필기 · 추가 · 실기 접수 중 하나라도 마감 전."""
    return any(b and b[1] >= today for b in map(_bounds, (r.written_reg, r.written_reg_extra, r.practical_reg)))


def rounds_for_cert(db: Session, cert: Certification, years: list[int] | None, upcoming: bool,
                    today: date) -> list[ExamRound]:
    """종목 지정 행이 있으면 그것만(등급 공통 행과 합치면 중복, 10-19 jp). 없을 때만 Q-Net 산업기사 → 「기사」 등급
    공통 행, 기능사 · 그 외는 빈 목록(종목마다 회차가 달라 등급 회차를 쓸 수 없음). 공통 행은 Q-Net 회차라
    KCA 등 다른 기관 산업기사에는 쓰지 않는다(명세 listCertRounds, 10-30). 시험 시작일 순."""
    q = select(ExamRound)
    if years is not None:
        q = q.where(ExamRound.impl_year.in_(years))
    rows = list(db.scalars(q.where(ExamRound.cert_id == cert.cert_id)))
    if not rows and not db.scalar(select(ExamRound.round_id).where(ExamRound.cert_id == cert.cert_id).limit(1)):
        if cert.grade == "산업기사" and cert.source == "qnet_tech":
            rows = list(db.scalars(q.where(ExamRound.cert_id.is_(None), ExamRound.qualgb == "T",
                                           ExamRound.description.like("% 기사 (%"))))
    if upcoming:
        rows = [r for r in rows if _any_reg_left(r, today)]
    return sorted(rows, key=lambda r: (_exam_start(r), r.impl_year, r.impl_seq, r.round_id))


def round_out(r, today: date) -> dict:
    """명세 Round."""
    return {"round_id": r.round_id, "impl_year": r.impl_year, "impl_seq": r.impl_seq, "label": r.description or "",
            "written_reg": to_range(r.written_reg), "written_reg_extra": to_range(r.written_reg_extra),
            "written_exam": to_range(r.written_exam),
            "written_pass": r.written_pass.isoformat() if r.written_pass else None,
            "practical_reg": to_range(r.practical_reg), "practical_exam": to_range(r.practical_exam),
            "practical_pass": r.practical_pass.isoformat() if r.practical_pass else None,
            "status": round_status(r, today)}


def _current_written_reg(r, today: date):
    """지금 열려 있거나 다음에 열릴 필기 접수 창 — 정기 접수가 끝났으면 추가접수 기간."""
    reg = _bounds(r.written_reg)
    if reg and today > reg[1] and _bounds(r.written_reg_extra):
        return r.written_reg_extra
    return r.written_reg


def next_round(rounds, today: date, written_passed: bool = False) -> dict | None:
    """명세 RoundBrief (C19). 필기 접수(추가접수 포함) 마감이 남은 가장 이른 회차의 필기. 필기가 없는 종목은 실기.
    필기 합격자(written_passed)면 실기 접수가 남은 회차도 후보. 필기 합격 유효기간은 판정하지 않는다."""
    cands: list[tuple[date, dict]] = []
    for r in rounds:
        written = [b for b in map(_bounds, (r.written_reg, r.written_reg_extra)) if b]
        if _bounds(r.written_reg) and max(e for _, e in written) >= today:
            reg = _current_written_reg(r, today)
            at = (_bounds(r.written_exam) or _bounds(reg) or (date.max, date.max))[0]
            cands.append((at, {"round_id": r.round_id, "label": r.description or "", "phase": "written",
                               "reg": to_range(reg), "exam": to_range(r.written_exam)}))
        prac = _bounds(r.practical_reg)
        if prac and prac[1] >= today and (not _bounds(r.written_reg) or written_passed):
            at = (_bounds(r.practical_exam) or prac)[0]
            cands.append((at, {"round_id": r.round_id, "label": r.description or "", "phase": "practical",
                               "reg": to_range(r.practical_reg), "exam": to_range(r.practical_exam)}))
    return min(cands, key=lambda c: c[0])[1] if cands else None


def round_brief(r, today: date, written_passed: bool = False) -> dict:
    """명세 RoundBrief — 사용자가 고른 회차 하나(내 자격증 목표 회차). next_round와 같은 C19 기준: 필기 접수가 있고
    필기 합격 전이면 필기(정기 접수가 끝났으면 추가접수 기간), 아니면 실기."""
    if _bounds(r.written_reg) and not (written_passed and _bounds(r.practical_reg)):
        phase, reg, exam = "written", _current_written_reg(r, today), r.written_exam
    else:
        phase, reg, exam = "practical", r.practical_reg, r.practical_exam
    return {"round_id": r.round_id, "label": r.description or "", "phase": phase,
            "reg": to_range(reg), "exam": to_range(exam)}
