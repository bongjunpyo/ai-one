"""GET /health — 운영용 상태 확인. 인증 없음, DB가 안 돼도 200 + db:false (명세 getHealth)."""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from server.core.deps import get_db

router = APIRouter(prefix="/health", tags=["system"])
log = logging.getLogger("server.health")


def ping(db: Session) -> bool:
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception as e:  # 세션은 만들어져도 접속은 여기서 실패한다
        log.warning("health db check failed: %s", type(e).__name__)
        return False


@router.get("", operation_id="getHealth")
def health(db: Session = Depends(get_db)) -> dict:
    return {"status": "ok", "db": ping(db)}
