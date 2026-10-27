"""/me/verification — 학생 인증 서류 제출 · 내 상태 (명세 verification 태그, C32~C34, BE-12)."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from server.core.deps import current_user, get_db, get_settings, now_dep
from server.core.errors import ApiError
from server.core.settings import Settings
from server.db.models import User
from server.services import verification as svc

router = APIRouter(prefix="/me/verification", tags=["verification"])
DocType = Literal["student_card", "enrollment_cert", "admission_letter"]


@router.get("", operation_id="getMyVerification")
def get_my_verification(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return svc.my_verification(db, user)


@router.post("", operation_id="submitVerification", status_code=201)
def submit_verification(doc_type: DocType = Form(), name: str = Form(min_length=1, max_length=30),
                        file: UploadFile = File(), user: User = Depends(current_user),
                        db: Session = Depends(get_db), now: datetime = Depends(now_dep),
                        cfg: Settings = Depends(get_settings)) -> dict:
    name = name.strip()
    if not name:
        raise ApiError(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", fields={"name": "이름을 적어 주세요."})
    data = file.file.read(svc.MAX_BYTES + 1)
    if len(data) > svc.MAX_BYTES:
        raise svc.too_large()
    return svc.submit(db, user, doc_type, name, data, now, cfg)
