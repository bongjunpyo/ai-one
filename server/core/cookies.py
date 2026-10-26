"""세션 쿠키 2개 (명세 components.headers.SetCookie · 계획서 BE-04).

access_token  Path=/api          Max-Age=ACCESS_TTL   — 모든 API 요청에
refresh_token Path=/api/v1/auth  Max-Age=REFRESH_TTL  — /auth/refresh · /auth/logout에만
둘 다 HttpOnly · SameSite=Lax · Secure=COOKIE_SECURE(운영 true)
"""

from fastapi import Response

from server.core.settings import Settings

ACCESS_COOKIE, ACCESS_PATH = "access_token", "/api"
REFRESH_COOKIE, REFRESH_PATH = "refresh_token", "/api/v1/auth"


def set_session_cookies(resp: Response, access: str, refresh: str, cfg: Settings) -> None:
    common = {"httponly": True, "samesite": "lax", "secure": cfg.cookie_secure}
    resp.set_cookie(ACCESS_COOKIE, access, max_age=cfg.access_ttl_seconds, path=ACCESS_PATH, **common)
    resp.set_cookie(REFRESH_COOKIE, refresh, max_age=cfg.refresh_ttl_seconds, path=REFRESH_PATH, **common)


def clear_session_cookies(resp: Response, cfg: Settings) -> None:
    common = {"httponly": True, "samesite": "lax", "secure": cfg.cookie_secure}
    resp.delete_cookie(ACCESS_COOKIE, path=ACCESS_PATH, **common)
    resp.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, **common)
