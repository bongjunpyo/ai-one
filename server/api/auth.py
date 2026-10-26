"""/auth — 인증번호 · 가입 · 로그인 · 갱신 · 로그아웃 · 재설정 (명세 auth 태그 7경로, 계획서 BE-04).

요청 모양은 명세 requestBody와 같게. 비밀번호 길이·동의 값은 일부러 스키마에서 막지 않는다 —
명세 오류 코드(WEAK_PASSWORD · CONSENT_REQUIRED)로 답하려고 서비스에서 본다.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from server.core.cookies import REFRESH_COOKIE, clear_session_cookies
from server.core.deps import current_user, get_db, get_settings, now_dep
from server.core.settings import Settings
from server.db.models import User
from server.services import auth as svc
from server.services.catalog import list_depts, school_entry_years
from server.services.me import me_of, school_brief

router = APIRouter(prefix="/auth", tags=["auth"])
Purpose = Literal["signup", "reset_password"]


class CodeIn(BaseModel):
    email: str = Field(max_length=320)
    purpose: Purpose


class VerifyIn(BaseModel):
    email: str = Field(max_length=320)
    purpose: Purpose
    code: str = Field(pattern=r"^[0-9]{6}$")


class SignupIn(BaseModel):
    verify_token: str
    password: str = Field(max_length=256)
    dept_id: str
    entry_year: int
    cur_year: int | None = Field(default=None, ge=1, le=4)
    cur_semester: Literal[1, 2] | None = None
    consent_privacy: bool
    consent_ai: bool = False


class LoginIn(BaseModel):
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=256)


class ResetIn(BaseModel):
    verify_token: str
    new_password: str = Field(max_length=256)


@router.post("/email/code", operation_id="sendEmailCode")
def send_email_code(body: CodeIn, db: Session = Depends(get_db), now: datetime = Depends(now_dep),
                    cfg: Settings = Depends(get_settings)) -> dict:
    email = svc.normalize_email(body.email)
    school = svc.issue_code(db, email, body.purpose, now, cfg)
    return {"school": school_brief(school), "expires_in": int(svc.CODE_TTL.total_seconds()),
            "resend_after": int(svc.RESEND_AFTER.total_seconds())}


@router.post("/email/verify", operation_id="verifyEmailCode")
def verify_email_code(body: VerifyIn, db: Session = Depends(get_db), now: datetime = Depends(now_dep),
                      cfg: Settings = Depends(get_settings)) -> dict:
    email = svc.normalize_email(body.email)
    school = svc.check_code(db, email, body.purpose, body.code, now, cfg)
    out = {"verify_token": svc.security.make_verify_token(email, body.purpose, school.school_id, now, cfg=cfg),
           "expires_in": int(svc.security.VERIFY_TTL.total_seconds()), "school": school_brief(school)}
    if body.purpose == "signup":
        out["departments"] = list_depts(db, school.school_id)
        out["entry_years"] = school_entry_years(db, school.school_id)
    return out


@router.post("/signup", operation_id="signup", status_code=201)
def signup(body: SignupIn, response: Response, db: Session = Depends(get_db), now: datetime = Depends(now_dep),
           cfg: Settings = Depends(get_settings)) -> dict:
    user = svc.create_user(db, body, now, cfg)
    svc.issue_session(db, user, response, now, cfg)
    db.commit()
    return me_of(db, user)


@router.post("/login", operation_id="login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db), now: datetime = Depends(now_dep),
          cfg: Settings = Depends(get_settings)) -> dict:
    user = svc.login(db, body.email.strip().lower(), body.password, now)
    svc.issue_session(db, user, response, now, cfg)
    db.commit()
    return me_of(db, user)


@router.post("/refresh", operation_id="refreshToken", status_code=204)
def refresh(request: Request, response: Response, db: Session = Depends(get_db), now: datetime = Depends(now_dep),
            cfg: Settings = Depends(get_settings)) -> Response:
    user = svc.rotate_refresh(db, request.cookies.get(REFRESH_COOKIE), now, cfg)
    svc.issue_session(db, user, response, now, cfg)
    db.commit()
    response.status_code = 204
    return response


@router.post("/logout", operation_id="logout", status_code=204)
def logout(request: Request, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db),
           cfg: Settings = Depends(get_settings)) -> Response:
    svc.revoke_refresh(db, user.user_id, request.cookies.get(REFRESH_COOKIE))
    db.commit()
    clear_session_cookies(response, cfg)
    response.status_code = 204
    return response


@router.post("/password/reset", operation_id="resetPassword", status_code=204)
def reset_password(body: ResetIn, response: Response, db: Session = Depends(get_db),
                   now: datetime = Depends(now_dep), cfg: Settings = Depends(get_settings)) -> Response:
    svc.reset_password(db, body.verify_token, body.new_password, now, cfg)
    db.commit()
    clear_session_cookies(response, cfg)
    response.status_code = 204
    return response
