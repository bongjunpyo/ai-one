"""FastAPI 앱.

라우터 규칙: server/api/<name>.py에 `router = APIRouter(prefix="/…", tags=[…])`를 두고 ROUTERS에 더한다.
모든 경로는 /api/v1 아래, 경로·메서드는 docs/api/openapi.yaml과 같아야 한다(tests/api/test_openapi_contract.py).

    docker compose up -d db api      # http://localhost:8000/api/v1/health
"""

from fastapi import FastAPI

from server.api import admin, auth, catalog, certs, chat, events, health, me, portfolio, verification
from server.core.errors import install_handlers
from server.core.settings import Settings, settings

API_PREFIX = "/api/v1"
ROUTERS = [health.router, auth.router, me.router, verification.router, catalog.router, certs.router, events.router,
           admin.router, admin.users_router, portfolio.router, chat.router]


def create_app(s: Settings | None = None) -> FastAPI:
    s = s or settings
    app = FastAPI(
        title="AI:ON 로드맵 API",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=None if s.is_prod else f"{API_PREFIX}/docs",
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None,
    )
    app.state.settings = s
    for r in ROUTERS:
        app.include_router(r, prefix=API_PREFIX)
    install_handlers(app)
    return app


app = create_app()
