"""글 → 벡터. 맥 Ollama의 임베딩 모델을 OpenAI 호환 /embeddings로 부른다 (C48 — Gemma와 같은 주소).

서버(/chat 질문)와 pipeline.notice_embed(공지 조각)가 같이 쓴다 — 같은 모델이어야 서로 비교할 수 있다.
로그에는 지연과 결과 종류만 남긴다. 글 내용은 남기지 않는다.
"""

import logging
import math
import time

import httpx

from server.core.settings import Settings
from server.db.models import EMBED_DIM

log = logging.getLogger("server.embed")


def embed(texts: list[str], cfg: Settings, transport: httpx.BaseTransport | None = None,
          timeout: float | None = None) -> list[list[float]] | None:
    """texts와 같은 순서의 단위 벡터. 꺼짐 · 제한 시간 넘음 · 오류 · 차원이 다르면 None — 부르는 쪽이 글자 검색만 한다."""
    if not cfg.llm_base_url or not cfg.embed_model or not texts:
        return None
    headers = {"Authorization": f"Bearer {cfg.llm_api_key}"} if cfg.llm_api_key else {}
    started = time.monotonic()
    result = "error"
    try:
        with httpx.Client(transport=transport, timeout=timeout or cfg.embed_timeout_seconds) as c:
            r = c.post(f"{cfg.llm_base_url.rstrip('/')}/embeddings", headers=headers,
                       json={"model": cfg.embed_model, "input": texts})
            r.raise_for_status()
            data = sorted(r.json()["data"], key=lambda d: d.get("index", 0))
        vecs = [[float(x) for x in d["embedding"]] for d in data]
        if len(vecs) != len(texts) or any(len(v) != EMBED_DIM for v in vecs):
            result = "shape"
            return None
        out = []
        for v in vecs:
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        result = "ok"
        return out
    except httpx.TimeoutException:
        result = "timeout"
        return None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        result = type(e).__name__
        return None
    finally:
        log.info("embed %s n=%d %.2fs", result, len(texts), time.monotonic() - started)
