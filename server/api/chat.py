"""POST /chat — 학교 공지 · 학사일정 챗봇 (명세 chat 태그 askChat, 계획서 BE-11).

사용자당 분당 10회. 횟수는 프로세스 메모리에 둔다 — 워커가 둘이면 워커마다 따로 센다(운영 2워커 → 많아야 분당 20회).
"""

import math
import threading
from datetime import date, datetime, timedelta
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from server.core.deps import approved_user, get_db, get_settings, now_dep, today_dep
from server.core.errors import ApiError
from server.core.settings import Settings
from server.db.models import User
from server.services import chat as svc

router = APIRouter(prefix="/chat", tags=["chat"])

RATE_LIMIT = 10
RATE_WINDOW = timedelta(seconds=60)
_lock = threading.Lock()


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=500)


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    history: list[ChatTurn] = Field(default_factory=list, max_length=4)

    @field_validator("question")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("질문을 적어 주세요.")
        return v.strip()


def llm_transport_dep() -> httpx.BaseTransport | None:
    """AI 호출 통로. 테스트가 httpx.MockTransport로 바꾼다."""
    return None


def check_rate(request: Request, user_id: int, now: datetime) -> None:
    """최근 60초 안의 요청이 10회면 429. 막힌 요청은 세지 않는다."""
    with _lock:
        hits = _hits(request)
        recent = [t for t in hits.get(user_id, []) if now - t < RATE_WINDOW]
        if len(recent) >= RATE_LIMIT:
            hits[user_id] = recent
            sec = max(1, math.ceil((recent[0] + RATE_WINDOW - now).total_seconds()))
            raise ApiError(429, "CHAT_RATE_LIMITED", "질문이 너무 잦아요. 잠시 후 다시 물어봐 주세요.",
                           details={"retry_after": sec}, headers={"Retry-After": str(sec)})
        hits[user_id] = recent + [now]


def _hits(request: Request) -> dict[int, list[datetime]]:
    state = request.app.state
    if not hasattr(state, "chat_hits"):
        state.chat_hits = {}
    return state.chat_hits


@router.post("", operation_id="askChat")
def ask_chat(body: ChatIn, request: Request, user: User = Depends(approved_user), db: Session = Depends(get_db),
             today: date = Depends(today_dep), now: datetime = Depends(now_dep), cfg: Settings = Depends(get_settings),
             transport: httpx.BaseTransport | None = Depends(llm_transport_dep)) -> dict:
    check_rate(request, user.user_id, now)
    return svc.answer(db, user, body.question, [t.model_dump() for t in body.history], today, cfg, transport)
