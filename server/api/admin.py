"""/admin/verifications — 학생 인증 목록 · 가린 사진 · 승인 · 반려 (명세 admin 태그, C35, BE-12).

관리자 화면은 11-06 뒤. 그 전에는 이 경로를 직접 부르거나 Pi 명령어(server/admin.py)를 쓴다.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from server.core.deps import admin_user, get_db, get_settings, now_dep
from server.core.errors import ApiError
from server.core.settings import Settings
from server.db.models import User
from server.services import verification as svc

router = APIRouter(prefix="/admin/verifications", tags=["admin"])


class RejectIn(BaseModel):
    reason: str = Field(min_length=1, max_length=200)


@router.get("", operation_id="listVerifications")
def list_verifications(status: Literal["pending", "approved", "rejected"] = "pending",
                       _: User = Depends(admin_user), db: Session = Depends(get_db)) -> dict:
    return {"items": svc.list_for_admin(db, status)}


@router.get("/{verification_id}/image", operation_id="getVerificationImage",
            response_class=Response, responses={200: {"content": {"image/jpeg": {}}}})
def get_verification_image(verification_id: int, _: User = Depends(admin_user),
                           db: Session = Depends(get_db)) -> Response:
    return Response(svc.masked_image_of(db, verification_id), media_type="image/jpeg",
                    headers={"Cache-Control": "no-store"})


@router.post("/{verification_id}/approve", operation_id="approveVerification")
def approve_verification(verification_id: int, admin: User = Depends(admin_user), db: Session = Depends(get_db),
                         now: datetime = Depends(now_dep), cfg: Settings = Depends(get_settings)) -> dict:
    return svc.approve(db, verification_id, admin.user_id, now, cfg)


@router.post("/{verification_id}/reject", operation_id="rejectVerification")
def reject_verification(verification_id: int, body: RejectIn, admin: User = Depends(admin_user),
                        db: Session = Depends(get_db), now: datetime = Depends(now_dep),
                        cfg: Settings = Depends(get_settings)) -> dict:
    reason = body.reason.strip()
    if not reason:
        raise ApiError(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", fields={"reason": "반려 사유를 적어 주세요."})
    return svc.reject(db, verification_id, admin.user_id, reason, now, cfg)
