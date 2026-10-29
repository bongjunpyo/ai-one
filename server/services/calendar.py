"""캘린더 일정 · 날짜별 겹침 (계획서 BE-08, 명세 B3 · /me/events).

순수 함수(EventSpan · day_loads · default_key_date · key_date_in_round)는 DB 없이 테스트한다.
추가(POST)와 수정(PATCH)은 같은 검사(_resolve)를 지난다 — 수정은 지금 값에 보낸 필드를 덮은 결과로 검사한다.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.db.models import Certification, ExamRound, User, UserEvent
from server.services.certs import cert_brief
from server.services.rounds import _bounds, rounds_for_cert, to_range

MAX_RANGE_DAYS = 92                 # to − from (명세: from부터 최대 92일)
MAX_LEVEL = 4                       # Figma CalendarDay Heat 0~4


@dataclass(frozen=True)
class EventSpan:
    period: tuple[date, date] | None      # 양 끝 포함
    key_date: date | None


def day_loads(events: Iterable[EventSpan], start: date, end: date) -> list[dict]:
    """명세 DayLoad — start~end 모든 날짜. load = 그날을 period로 덮는 수, level = min(load, 4),
    key_dates = 그날이 응시일 · 마감일인 수(load에 안 넣음)."""
    spans = list(events)
    out = []
    d = start
    while d <= end:
        load = sum(1 for s in spans if s.period and s.period[0] <= d <= s.period[1])
        keys = sum(1 for s in spans if s.key_date == d)
        out.append({"date": d.isoformat(), "load": load, "level": min(load, MAX_LEVEL), "key_dates": keys})
        d += timedelta(days=1)
    return out


def _exam(r, phase: str):
    return _bounds(r.written_exam if phase == "written" else r.practical_exam)


def default_key_date(r, phase: str) -> date | None:
    """회차 그 단계 시험 시작일. 시험일이 없으면 None(채우지 않음)."""
    b = _exam(r, phase)
    return b[0] if b else None


def key_date_in_round(r, phase: str, d: date) -> bool:
    """응시일이 그 단계 시험 기간 안인가(양 끝 포함). 시험일이 없는 회차는 검사하지 않는다."""
    b = _exam(r, phase)
    return b is None or b[0] <= d <= b[1]


def default_title(cert: Certification) -> str:
    return f"{cert.name} 준비"


# ── DB ───────────────────────────────────────────────────

def _fields_error(fields: dict[str, str]) -> ApiError:
    return ApiError(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", fields=fields)


def _to_db_range(p: tuple[date, date] | None) -> Range | None:
    return Range(p[0], p[1] + timedelta(days=1), bounds="[)") if p else None


def _span(e: UserEvent) -> EventSpan:
    return EventSpan(period=_bounds(e.period), key_date=e.key_date)


def event_out(db: Session, e: UserEvent) -> dict:
    """명세 Event."""
    cert = db.get(Certification, e.cert_id) if e.cert_id else None
    rnd = db.get(ExamRound, e.round_id) if e.round_id else None
    return {
        "event_id": e.event_id, "kind": e.kind, "title": e.title,
        "cert": cert_brief(cert) if cert else None,
        "round": {"round_id": rnd.round_id, "label": rnd.description or "", "phase": e.round_phase} if rnd else None,
        "period": to_range(e.period), "key_date": e.key_date.isoformat() if e.key_date else None,
        "memo": e.memo, "created_at": e.created_at.isoformat(), "updated_at": e.updated_at.isoformat(),
    }


def _resolve(db: Session, kind: str, v: dict, today: date, check_round: bool) -> dict:
    """명세 POST 규칙. v = {title, cert_id, round_id, round_phase, period(start, end)|None, key_date, memo}.
    key_date가 None이고 회차가 있으면 그 단계 시험 시작일로 채운다. 반환은 저장할 값."""
    if kind == "project" and (v["cert_id"] or v["round_id"] is not None):
        raise ApiError(400, "VALIDATION_FAILED", "프로젝트에는 자격증·회차를 넣을 수 없어요.")
    fields: dict[str, str] = {}
    title = (v["title"] or "").strip()
    if kind == "project" and not title:
        fields["title"] = "프로젝트 이름을 적어 주세요."
    period = v["period"]
    if period and period[1] < period[0]:
        fields["period.end"] = "종료일이 시작일보다 빠릅니다."
    if v["round_id"] is not None and not v["round_phase"]:
        fields["round_phase"] = "회차를 고르면 필기/실기를 정해 주세요."
    cert, key_date = None, v["key_date"]
    if kind == "cert":
        if v["cert_id"]:
            cert = db.get(Certification, v["cert_id"])
            if cert is None:
                raise ApiError(400, "INVALID_CERT", "없는 자격증이에요.")
        if v["round_id"] is not None and v["round_phase"] and check_round:
            rnd = None
            if cert is not None:
                rnd = next((r for r in rounds_for_cert(db, cert, None, False, today) if r.round_id == v["round_id"]),
                           None)
            if rnd is None:
                raise ApiError(400, "INVALID_ROUND", "그 자격증의 회차가 아니에요.")
            if key_date is None:
                key_date = default_key_date(rnd, v["round_phase"])
            elif not key_date_in_round(rnd, v["round_phase"], key_date):
                raise ApiError(400, "DATE_OUTSIDE_ROUND", "응시일이 회차 시험 기간 밖이에요.")
        if not title:
            if cert is not None:
                title = default_title(cert)
            else:
                fields.setdefault("title", "자격증을 고르거나 이름을 적어 주세요.")
    if period is None and key_date is None:
        fields["period"] = "기간이나 날짜 중 하나는 필요해요."
    if fields:
        raise _fields_error(fields)
    return {"title": title, "cert_id": v["cert_id"] if kind == "cert" else None,
            "round_id": v["round_id"] if kind == "cert" else None,
            "round_phase": v["round_phase"] if kind == "cert" and v["round_id"] is not None else None,
            "period": _to_db_range(period), "key_date": key_date, "memo": v["memo"]}


def list_events(db: Session, user: User, frm: date, to: date, kind: str | None) -> dict:
    if to < frm:
        raise _fields_error({"to": "기간을 확인해 주세요."})
    if (to - frm).days > MAX_RANGE_DAYS:
        raise ApiError(400, "RANGE_TOO_LONG", "한 번에 92일까지 볼 수 있어요.")
    q = select(UserEvent).where(UserEvent.user_id == user.user_id, or_(
        UserEvent.period.overlaps(_to_db_range((frm, to))),
        UserEvent.key_date.between(frm, to)))
    if kind:
        q = q.where(UserEvent.kind == kind)
    rows = sorted(db.scalars(q), key=lambda e: ((_bounds(e.period) or (e.key_date,))[0] or date.max, e.event_id))
    return {"from": frm.isoformat(), "to": to.isoformat(), "events": [event_out(db, e) for e in rows],
            "days": day_loads(map(_span, rows), frm, to)}


def create_event(db: Session, user: User, body: dict, today: date) -> UserEvent:
    vals = _resolve(db, body["kind"], body, today, check_round=True)
    e = UserEvent(user_id=user.user_id, kind=body["kind"], **vals)
    db.add(e)
    db.commit()
    db.refresh(e)
    return e


def get_own(db: Session, user: User, event_id: int) -> UserEvent:
    e = db.get(UserEvent, event_id)
    if e is None or e.user_id != user.user_id:                   # 남의 일정은 있는지도 알리지 않는다
        raise ApiError(404, "NOT_FOUND", "찾을 수 없습니다.")
    return e


ROUND_KEYS = {"cert_id", "round_id", "round_phase", "key_date"}


def update_event(db: Session, e: UserEvent, patch: dict, today: date) -> UserEvent:
    """보낸 필드만 덮고(null이면 지움) POST 규칙으로 다시 검사. 회차를 바꾸면서 key_date를 안 보내면 다시 채운다.
    회차 · 응시일과 무관한 수정(메모 등)은 회차를 다시 검사하지 않는다 — 재적재로 시험일이 바뀐 일정도 메모는 고칠 수 있게."""
    cur = {"title": e.title, "cert_id": e.cert_id, "round_id": e.round_id, "round_phase": e.round_phase,
           "period": _bounds(e.period), "key_date": e.key_date, "memo": e.memo}
    merged = cur | patch
    if ({"round_id", "round_phase"} & patch.keys()) and "key_date" not in patch and merged["round_id"] is not None:
        merged["key_date"] = None
    vals = _resolve(db, e.kind, merged, today, check_round=bool(ROUND_KEYS & patch.keys()))
    for k, val in vals.items():
        setattr(e, k, val)
    db.commit()
    db.refresh(e)
    return e
