"""/me — 내 정보 조회 · 수정 · 탈퇴 · 비밀번호 변경 (명세 me 태그 4경로, 계획서 BE-05)
+ 이수 과목 · 졸업요건 진행률 · 내 자격증 상태 (progress · my-certs 태그, 계획서 BE-09)."""

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from server.core import security
from server.core.cookies import clear_session_cookies
from server.core.deps import current_user, get_db, get_settings, now_dep, today_dep
from server.core.errors import ApiError
from server.core.settings import Settings
from server.db.models import EmailVerification, User
from server.services import auth as auth_svc
from server.services import my_certs as my_certs_svc
from server.services import progress as progress_svc
from server.services.me import me_of, update_me

router = APIRouter(prefix="/me", tags=["me"])


class MePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")      # email 등 명세 밖 필드는 400
    dept_id: str | None = None
    entry_year: int | None = None
    cur_year: int | None = Field(default=None, ge=1, le=4)
    cur_semester: Literal[1, 2] | None = None
    target_job: str | None = Field(default=None, max_length=200)
    consent_ai: bool | None = None


class DeleteIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(max_length=256)


class UserCourseIn(BaseModel):
    course_id: str = Field(max_length=160)
    status: Literal["completed", "planned"]
    taken_year: int | None = None
    taken_semester: Literal[1, 2] | None = None


class CoursesIn(BaseModel):
    items: list[UserCourseIn] = Field(max_length=300)


class UserCertIn(BaseModel):
    status: Literal["interested", "preparing", "registered", "written_passed", "acquired"]
    target_round_id: int | None = None
    acquired_on: date | None = None
    score: int | None = None
    score_expires_on: date | None = None


@router.get("", operation_id="getMe")
def get_me(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return me_of(db, user)


@router.patch("", operation_id="updateMe")
def patch_me(body: MePatch, user: User = Depends(current_user), db: Session = Depends(get_db),
             now: datetime = Depends(now_dep)) -> dict:
    update_me(db, user, body.model_dump(include=body.model_fields_set), now)
    db.commit()
    return me_of(db, user)


@router.delete("", operation_id="deleteMe", status_code=204)
def delete_me(body: DeleteIn, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db),
              cfg: Settings = Depends(get_settings)) -> Response:
    if not security.verify_password(body.password, user.password_hash):
        raise ApiError(401, "INVALID_CREDENTIALS", "비밀번호가 맞지 않아요.")
    # 사용자 표 6개 + refresh는 ON DELETE CASCADE. 인증번호는 FK가 없어 이메일로 지운다 (결정 41)
    db.execute(delete(EmailVerification).where(EmailVerification.email == user.email))
    db.delete(user)
    db.commit()
    clear_session_cookies(response, cfg)
    response.status_code = 204
    return response


@router.put("/password", operation_id="changePassword", status_code=204)
def change_password(body: PasswordIn, response: Response, user: User = Depends(current_user),
                    db: Session = Depends(get_db), now: datetime = Depends(now_dep),
                    cfg: Settings = Depends(get_settings)) -> Response:
    if not security.verify_password(body.current_password, user.password_hash):
        raise ApiError(401, "INVALID_CREDENTIALS", "현재 비밀번호가 맞지 않아요.")
    auth_svc.check_password_rule(body.new_password)
    user.password_hash = security.hash_password(body.new_password)
    auth_svc.revoke_all(db, user.user_id)          # 다른 기기 로그아웃
    auth_svc.issue_session(db, user, response, now, cfg)   # 이 기기는 새 쿠키로 유지
    db.commit()
    response.status_code = 204
    return response


# ── BE-09 이수 과목 · 졸업요건 진행률 ─────────────────────

@router.get("/courses", operation_id="listMyCourses", tags=["progress"])
def list_my_courses(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return {"items": progress_svc.list_courses(db, user)}


@router.put("/courses", operation_id="replaceMyCourses", tags=["progress"])
def replace_my_courses(body: CoursesIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    items = progress_svc.replace_courses(db, user, [i.model_dump() for i in body.items])
    db.commit()
    return {"items": items}


@router.get("/progress", operation_id="getProgress", tags=["progress"])
def get_progress(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return progress_svc.grad_progress(db, user)


# ── BE-09 내 자격증 상태 ─────────────────────────────────

@router.get("/certs", operation_id="listMyCerts", tags=["my-certs"])
def list_my_certs(user: User = Depends(current_user), db: Session = Depends(get_db),
                  today: date = Depends(today_dep)) -> dict:
    return {"items": my_certs_svc.list_my_certs(db, user, today)}


@router.put("/certs/{cert_id}", operation_id="putMyCert", tags=["my-certs"])
def put_my_cert(cert_id: str, body: UserCertIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                now: datetime = Depends(now_dep), today: date = Depends(today_dep)) -> dict:
    out = my_certs_svc.put_my_cert(db, user, cert_id, body.model_dump(), now, today)
    db.commit()
    return out


@router.delete("/certs/{cert_id}", operation_id="deleteMyCert", tags=["my-certs"], status_code=204)
def delete_my_cert(cert_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Response:
    my_certs_svc.delete_my_cert(db, user, cert_id)
    db.commit()
    return Response(status_code=204)
