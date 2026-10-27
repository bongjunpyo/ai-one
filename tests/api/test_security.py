"""BE-03 보안 유틸 — 계획서 §5 BE-03 테스트 표 + C30 비밀번호 규칙."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from server.core import security as sec
from server.core.settings import Settings

CFG = Settings(app_env="test", jwt_secret="test-secret-" + "x" * 32)
NOW = datetime.now(UTC)


def test_verify_password_ok_and_wrong():
    h = sec.hash_password("abcdef1!")
    assert h.startswith("$argon2id$")
    assert sec.verify_password("abcdef1!", h)
    assert not sec.verify_password("abcdef1@", h)
    assert not sec.verify_password("abcdef1!", "not-a-hash")


# 웹 src/lib/password.test.ts와 같은 표 — 두 쪽 결과가 같아야 한다
@pytest.mark.parametrize(("pw", "ok"), [
    ("abcdef1!", True),
    ("Aa1!Aa1!" + "x" * 56, True),      # 64자
    ("abcdefg1", False),                # 기호 없음
    ("abcdefg!", False),                # 숫자 없음
    ("1234567!", False),                # 영문 없음
    ("abcdef1-", False),                # 허용 기호 없음
    ("abcd1!-x", False),                # 허용 기호 + 목록 밖 기호
    ("abcd1! x", False),                # 공백
    ("ab1!", False),                    # 8자 미만
    ("1234567a!" * 8, False),           # 72자
    ("한글비밀번호1!", False),
    ("abcdef1!\n", False),              # 끝 줄바꿈 ($ 함정)
])
def test_is_strong_password(pw, ok):
    assert sec.is_strong_password(pw) is ok


def test_access_token_roundtrip():
    tok = sec.make_access_token(42, NOW, cfg=CFG)
    assert sec.decode_access_token(tok, cfg=CFG) == 42
    claims = jwt.decode(tok, CFG.jwt_secret, algorithms=["HS256"])
    assert claims["type"] == "access" and claims["exp"] - claims["iat"] == CFG.access_ttl_seconds


def test_access_token_expired_raises():
    tok = sec.make_access_token(42, NOW - timedelta(minutes=16), cfg=CFG)
    with pytest.raises(sec.TokenExpired):
        sec.decode_access_token(tok, cfg=CFG)


def test_access_token_wrong_secret_or_type_raises():
    other = Settings(app_env="test", jwt_secret="other-" + "y" * 32)
    with pytest.raises(sec.TokenInvalid):
        sec.decode_access_token(sec.make_access_token(1, NOW, cfg=other), cfg=CFG)
    verify = sec.make_verify_token("t1@mjc.ac.kr", "signup", NOW, cfg=CFG)
    with pytest.raises(sec.TokenInvalid):
        sec.decode_access_token(verify, cfg=CFG)
    with pytest.raises(sec.TokenInvalid):
        sec.decode_access_token("garbage", cfg=CFG)


def test_verify_token_roundtrip():
    tok = sec.make_verify_token("t1@mjc.ac.kr", "signup", NOW, cfg=CFG)
    assert sec.decode_verify_token(tok, "signup", cfg=CFG) == sec.VerifyClaims("t1@mjc.ac.kr", "signup")


def test_verify_token_ignores_old_school_claim():
    """C32 이전 토큰(school_id 클레임 있음)도 email · purpose만 본다."""
    tok = sec._encode({"sub": "t1@mjc.ac.kr", "type": "verify", "purpose": "signup", "school_id": "mjc"},
                      NOW, sec.VERIFY_TTL, CFG)
    assert sec.decode_verify_token(tok, "signup", now=NOW, cfg=CFG) == sec.VerifyClaims("t1@mjc.ac.kr", "signup")


def test_verify_token_purpose_mismatch_raises():
    tok = sec.make_verify_token("t1@mjc.ac.kr", "signup", NOW, cfg=CFG)
    with pytest.raises(sec.TokenInvalid):
        sec.decode_verify_token(tok, "reset_password", cfg=CFG)


def test_verify_token_expires_after_30_min():
    tok = sec.make_verify_token("t1@mjc.ac.kr", "signup", NOW - timedelta(minutes=31), cfg=CFG)
    with pytest.raises(sec.TokenExpired):
        sec.decode_verify_token(tok, "signup", cfg=CFG)


def test_refresh_token_raw_and_hash():
    raw, hashed = sec.new_refresh_token()
    assert len(raw) >= 43 and sec.hash_token(raw) == hashed and len(hashed) == 64
    assert sec.new_refresh_token()[0] != raw


def test_code_six_digits_and_keyed_hash():
    codes = {sec.new_code() for _ in range(200)}
    assert all(len(c) == 6 and c.isdigit() for c in codes) and len(codes) > 150
    h = sec.hash_code("012345", cfg=CFG)
    assert h == sec.hash_code("012345", cfg=CFG) != sec.hash_code("012346", cfg=CFG)
    # 키(JWT_SECRET)가 다르면 해시가 다르다 — DB만 새도 6자리를 바로 역산하지 못하게
    assert h != sec.hash_code("012345", cfg=Settings(app_env="test", jwt_secret="other-" + "y" * 32))


def test_decode_uses_given_now():
    tok = sec.make_access_token(7, NOW, cfg=CFG)
    assert sec.decode_access_token(tok, now=NOW + timedelta(minutes=14), cfg=CFG) == 7
    with pytest.raises(sec.TokenExpired):
        sec.decode_access_token(tok, now=NOW + timedelta(minutes=15), cfg=CFG)
