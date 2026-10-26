"""비밀번호 해시 · JWT(access · verify) · refresh 토큰 · 인증번호 (계획서 BE-03).

시간은 인자 now로 받는다(테스트가 시계를 돌리지 않게). 설정은 cfg로 바꿀 수 있고 기본은 server.core.settings.
"""

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from server.core.settings import Settings, settings

Purpose = Literal["signup", "reset_password"]
ALG = "HS256"
VERIFY_TTL = timedelta(minutes=30)

_ph = PasswordHasher()                        # argon2id 기본값 (B2)
# C30 — 8~64자 · 영문·숫자·!@#$%^&*만 · 셋 다 1개 이상. \Z: 끝 줄바꿈 허용 안 함
_PW_ALLOWED = re.compile(r"[A-Za-z0-9!@#$%^&*]{8,64}\Z")


class TokenExpired(Exception):
    pass


class TokenInvalid(Exception):
    pass


@dataclass(frozen=True)
class VerifyClaims:
    email: str
    purpose: str


# ── 비밀번호 ─────────────────────────────────────────────

def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, pw)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def is_strong_password(pw: str) -> bool:
    return (bool(_PW_ALLOWED.match(pw)) and re.search(r"[A-Za-z]", pw) is not None
            and re.search(r"\d", pw) is not None and re.search(r"[!@#$%^&*]", pw) is not None)


# ── JWT ──────────────────────────────────────────────────

def _encode(claims: dict, now: datetime, ttl: timedelta, cfg: Settings) -> str:
    iat = int(now.timestamp())
    return jwt.encode(claims | {"iat": iat, "exp": iat + int(ttl.total_seconds())}, cfg.jwt_secret, algorithm=ALG)


def _decode(token: str, typ: str, cfg: Settings, now: datetime | None) -> dict:
    """서명·형식은 PyJWT가, 만료는 now(기본 실제 시각)로 직접 본다 — API 테스트가 시계를 옮길 수 있게."""
    try:
        claims = jwt.decode(token, cfg.jwt_secret, algorithms=[ALG],
                            options={"require": ["exp", "iat", "type"], "verify_exp": False, "verify_iat": False})
    except jwt.InvalidTokenError as e:
        raise TokenInvalid from e
    if claims.get("type") != typ or not isinstance(claims.get("exp"), int):
        raise TokenInvalid
    if (now or datetime.now(UTC)).timestamp() >= claims["exp"]:
        raise TokenExpired
    return claims


def make_access_token(user_id: int, now: datetime, *, cfg: Settings = settings) -> str:
    return _encode({"sub": str(user_id), "type": "access"}, now, timedelta(seconds=cfg.access_ttl_seconds), cfg)


def decode_access_token(token: str, *, now: datetime | None = None, cfg: Settings = settings) -> int:
    claims = _decode(token, "access", cfg, now)
    try:
        return int(claims["sub"])
    except (KeyError, ValueError) as e:
        raise TokenInvalid from e


def make_verify_token(email: str, purpose: Purpose, now: datetime, *, cfg: Settings = settings) -> str:
    """C32 — 학교는 이메일로 정하지 않으므로 토큰에 없다(가입 때 school_id를 따로 받는다)."""
    return _encode({"sub": email, "type": "verify", "purpose": purpose}, now, VERIFY_TTL, cfg)


def decode_verify_token(token: str, purpose: Purpose, *, now: datetime | None = None,
                        cfg: Settings = settings) -> VerifyClaims:
    c = _decode(token, "verify", cfg, now)
    if c.get("purpose") != purpose or not c.get("sub"):
        raise TokenInvalid
    return VerifyClaims(c["sub"], c["purpose"])                 # 옛 토큰의 school_id 클레임은 무시


# ── refresh · 인증번호 ────────────────────────────────────

def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str]:
    """(쿠키에 줄 원문, DB에 둘 sha256 hex). 원문은 저장하지 않는다."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(code: str, *, cfg: Settings = settings) -> str:
    """HMAC-SHA256(JWT_SECRET). 6자리는 경우의 수가 100만뿐이라 키 없는 해시는 DB 유출 시 바로 역산된다."""
    return hmac.new(cfg.jwt_secret.encode(), code.encode(), hashlib.sha256).hexdigest()


def hmac_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)
