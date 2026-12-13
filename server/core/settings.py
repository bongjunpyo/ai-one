"""환경변수 → Settings. 목록은 계획서 §4 「환경변수 (백엔드)」.

.env는 pipeline.env.load_env로 읽는다(셸 값이 우선). 키 값은 로그에 남기지 않는다.
챗봇 AI는 LLM_BASE_URL · LLM_MODEL(C49 FactChat) — 비어 있으면 /chat이 검색 결과만 돌려준다.
임베딩은 EMBED_BASE_URL(C48 맥 Ollama) — 비어 있으면 LLM_BASE_URL과 같은 주소를 쓴다.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from pipeline.env import load_env

ROOT = Path(__file__).resolve().parents[2]
DEV_JWT_SECRET = "dev-only-not-a-secret"


def _bool(v: str | None, default: bool) -> bool:
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    app_env: str = "dev"                                  # dev | test | prod
    database_url: str = ""
    jwt_secret: str = DEV_JWT_SECRET
    cookie_secure: bool = False
    access_ttl_seconds: int = 900
    refresh_ttl_seconds: int = 1_209_600
    refresh_grace_seconds: int = 30
    smtp_host: str = ""                                   # 비면 메일을 콘솔로 (개발)
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = field(default="", repr=False)
    smtp_from: str = ""
    smtp_from_name: str = "fde.stdrd.store"
    smtp_use_tls: bool = True
    admin_notify_email: str = ""                          # 새 학생 인증 요청 알림 받을 주소 (BE-12). 비면 안 보냄
    llm_base_url: str = ""                                # 챗봇 AI(OpenAI 호환, C49 — FactChat). 비면 검색 결과만
    llm_model: str = ""
    llm_api_key: str = field(default="", repr=False)
    llm_timeout_seconds: float = 10.0
    embed_base_url: str = ""                              # 임베딩 주소(C48 — 맥 Ollama). 비면 llm_base_url · llm_api_key를 그대로 쓴다
    embed_api_key: str = field(default="", repr=False)    # embed_base_url을 따로 둘 때만 쓴다 — 챗봇 키를 다른 서버로 보내지 않는다
    embed_model: str = ""                                 # 의미 검색 임베딩 모델(C48). 비면 글자 검색만
    embed_timeout_seconds: float = 3.0                    # 질문 벡터를 기다리는 시간 — 넘으면 글자 검색만

    @property
    def embed_endpoint(self) -> tuple[str, str]:
        """(임베딩 주소, 키). 주소를 따로 두면 그 키만, 아니면 챗봇 주소와 키."""
        if self.embed_base_url:
            return self.embed_base_url, self.embed_api_key
        return self.llm_base_url, self.llm_api_key

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        e = os.environ if env is None else env
        s = cls(
            app_env=e.get("APP_ENV", "dev"),
            database_url=e.get("DATABASE_URL", ""),
            jwt_secret=e.get("JWT_SECRET") or DEV_JWT_SECRET,
            cookie_secure=_bool(e.get("COOKIE_SECURE"), False),
            access_ttl_seconds=int(e.get("ACCESS_TTL_SECONDS", 900)),
            refresh_ttl_seconds=int(e.get("REFRESH_TTL_SECONDS", 1_209_600)),
            refresh_grace_seconds=int(e.get("REFRESH_GRACE_SECONDS", 30)),
            smtp_host=e.get("SMTP_HOST", ""),
            smtp_port=int(e.get("SMTP_PORT", 587)),
            smtp_user=e.get("SMTP_USER", ""),
            smtp_password=e.get("SMTP_PASSWORD", ""),
            smtp_from=e.get("SMTP_FROM", ""),
            smtp_from_name=e.get("SMTP_FROM_NAME", "fde.stdrd.store"),
            smtp_use_tls=_bool(e.get("SMTP_USE_TLS"), True),
            admin_notify_email=e.get("ADMIN_NOTIFY_EMAIL", ""),
            llm_base_url=e.get("LLM_BASE_URL", ""),
            llm_model=e.get("LLM_MODEL", ""),
            llm_api_key=e.get("LLM_API_KEY", ""),
            llm_timeout_seconds=float(e.get("LLM_TIMEOUT_SECONDS", 10)),
            embed_base_url=e.get("EMBED_BASE_URL", ""),
            embed_api_key=e.get("EMBED_API_KEY", ""),
            embed_model=e.get("EMBED_MODEL", ""),
            embed_timeout_seconds=float(e.get("EMBED_TIMEOUT_SECONDS", 3)),
        )
        if s.is_prod and (s.jwt_secret == DEV_JWT_SECRET or len(s.jwt_secret) < 32):
            raise RuntimeError("운영(APP_ENV=prod)에는 32자 이상 JWT_SECRET이 필요하다")
        if s.is_prod and not s.cookie_secure:
            raise RuntimeError("운영(APP_ENV=prod)에는 COOKIE_SECURE=true가 필요하다")
        return s


load_env(ROOT / ".env")
settings = Settings.from_env()
