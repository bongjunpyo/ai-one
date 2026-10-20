"""오류 봉투 — 명세 components.schemas.Error: {"error": {code, message, fields?, details?}}.

라우터·서비스는 ApiError만 던진다. 그 밖의 예외는 500 INTERNAL로 감추고 서버 로그에만 남긴다.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("server.errors")

INTERNAL_MESSAGE = "잠시 후 다시 시도해 주세요."
VALIDATION_MESSAGE = "입력값을 확인해 주세요."
_LOC_ROOTS = {"body", "query", "path", "header", "cookie"}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str,
                 fields: dict[str, str] | None = None, details: dict | None = None,
                 headers: dict[str, str] | None = None):
        super().__init__(code)
        self.status, self.code, self.message = status, code, message
        self.fields, self.details, self.headers = fields, details, headers


def envelope(code: str, message: str, fields: dict[str, str] | None = None, details: dict | None = None) -> dict:
    err: dict = {"code": code, "message": message}
    if fields:
        err["fields"] = fields
    if details:
        err["details"] = details
    return {"error": err}


def field_path(loc: tuple | list) -> str:
    """('body', 'period', 'end') → 'period.end'. 맨 앞 위치 이름(body·query…)은 뗀다 — 명세 예시와 같게."""
    parts = [str(p) for p in loc]
    if len(parts) > 1 and parts[0] in _LOC_ROOTS:
        parts = parts[1:]
    return ".".join(parts)


async def _api_error(_: Request, e: ApiError) -> JSONResponse:
    return JSONResponse(envelope(e.code, e.message, e.fields, e.details), status_code=e.status, headers=e.headers)


async def _validation(_: Request, e: RequestValidationError) -> JSONResponse:
    fields: dict[str, str] = {}
    for err in e.errors():
        fields.setdefault(field_path(err.get("loc", ())), err.get("msg", ""))
    return JSONResponse(envelope("VALIDATION_FAILED", VALIDATION_MESSAGE, fields), status_code=400)


_HTTP_CODES = {404: ("NOT_FOUND", "찾을 수 없습니다."),
               405: ("METHOD_NOT_ALLOWED", "지원하지 않는 요청 방식입니다.")}


async def _http(_: Request, e: StarletteHTTPException) -> JSONResponse:
    code, message = _HTTP_CODES.get(e.status_code, ("HTTP_ERROR", INTERNAL_MESSAGE))
    return JSONResponse(envelope(code, message), status_code=e.status_code, headers=getattr(e, "headers", None))


async def _internal(request: Request, e: Exception) -> JSONResponse:
    # 요청 본문은 남기지 않는다 — 비밀번호·인증번호가 들어 있을 수 있다 (결정 41)
    log.exception("unhandled %s %s", request.method, request.url.path)
    return JSONResponse(envelope("INTERNAL", INTERNAL_MESSAGE), status_code=500)


def install_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(StarletteHTTPException, _http)
    app.add_exception_handler(Exception, _internal)
