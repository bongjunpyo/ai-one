"""/admin — 학생 인증 목록 · 가린 사진 · 승인 · 반려 (C35, BE-12) + 회원 목록 · 탈퇴 처리 (C41, BE-13). 명세 admin 태그.

관리자 화면은 FE-14(마이페이지 로그인 승인 · 회원 탈퇴 처리 탭). 관리자 지정은 Pi 명령어 server/admin.py grant.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from server.core.deps import admin_user, get_db, get_settings, now_dep
from server.core.errors import ApiError
from server.core.settings import Settings
from server.db.models import User
from server.services import members
from server.services import verification as svc

router = APIRouter(prefix="/admin/verifications", tags=["admin"])
users_router = APIRouter(prefix="/admin/users", tags=["admin"])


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


# ── 회원 탈퇴 처리 (C41, BE-13) ─────────────────────────

@users_router.get("", operation_id="listUsers")
def list_users(q: str | None = Query(default=None, min_length=1, max_length=100),
               _: User = Depends(admin_user), db: Session = Depends(get_db)) -> dict:
    return {"items": members.list_users(db, q)}


@users_router.delete("/{user_id}", operation_id="deleteUser", status_code=204)
def delete_user(user_id: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)) -> Response:
    members.delete_user(db, user_id)
    db.commit()
    members.log_deleted(admin.user_id, user_id)
    return Response(status_code=204)
