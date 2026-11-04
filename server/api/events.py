"""/me/events — 캘린더 일정 4경로 (명세 calendar 태그, 계획서 BE-08). 내 일정만 — 남의 event_id는 404."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from server.core.deps import approved_user, get_db, today_dep
from server.db.models import User
from server.services import calendar as svc

router = APIRouter(prefix="/me/events", tags=["calendar"])


class DateRangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date
    end: date


class _EventFields(BaseModel):
    model_config = ConfigDict(extra="forbid")          # kind 바꾸기 등 명세 밖 필드는 400
    title: str | None = Field(default=None, max_length=60)
    cert_id: str | None = Field(default=None, max_length=64)
    round_id: int | None = None
    round_phase: Literal["written", "practical"] | None = None
    period: DateRangeIn | None = None
    key_date: date | None = None
    memo: str | None = Field(default=None, max_length=500)


class EventIn(_EventFields):
    kind: Literal["cert", "project"]


class EventPatchIn(_EventFields):
    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("바꿀 값이 없어요.")          # 명세 EventPatch minProperties: 1
        return self


def _values(body: _EventFields, only_set: bool) -> dict:
    d = body.model_dump(include=body.model_fields_set if only_set else None)
    if "period" in d:
        p = body.period
        d["period"] = (p.start, p.end) if p else None
    return d


@router.get("", operation_id="listEvents")
def list_events(frm: date = Query(alias="from"), to: date = Query(), kind: Literal["cert", "project"] | None = None,
                user: User = Depends(approved_user), db: Session = Depends(get_db)) -> dict:
    return svc.list_events(db, user, frm, to, kind)


@router.post("", operation_id="createEvent", status_code=201)
def create_event(body: EventIn, user: User = Depends(approved_user), db: Session = Depends(get_db),
                 today: date = Depends(today_dep)) -> dict:
    return svc.event_out(db, svc.create_event(db, user, _values(body, only_set=False), today))


@router.patch("/{event_id}", operation_id="updateEvent")
def update_event(event_id: int, body: EventPatchIn, user: User = Depends(approved_user),
                 db: Session = Depends(get_db), today: date = Depends(today_dep)) -> dict:
    e = svc.get_own(db, user, event_id)
    return svc.event_out(db, svc.update_event(db, e, _values(body, only_set=True), today))


@router.delete("/{event_id}", operation_id="deleteEvent", status_code=204)
def delete_event(event_id: int, user: User = Depends(approved_user), db: Session = Depends(get_db)) -> Response:
    db.delete(svc.get_own(db, user, event_id))
    db.commit()
    return Response(status_code=204)
