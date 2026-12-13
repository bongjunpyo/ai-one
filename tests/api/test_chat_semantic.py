"""BE-14 /chat 의미 검색 — 공지 조각 벡터(pipeline.notice_embed) + 글자 점수 합산 (C23 · C48).

맥 Ollama는 부르지 않는다 — httpx.MockTransport로 바꾸고, 벡터는 손으로 만든 단위 벡터를 쓴다.

    docker compose run --rm app pytest -q tests/api/test_chat_semantic.py
"""

import json
import math
from datetime import date

import httpx
import pytest
from sqlalchemy import delete, func, select

from pipeline import notice_embed as pe
from server.core.settings import Settings
from server.db.models import EMBED_DIM, SchoolNotice, SchoolNoticeChunk
from server.services import chat as svc
from server.services.embed import embed
from tests.api.conftest import TODAY

CFG = Settings(llm_base_url="http://llm.test/v1", llm_model="gemma-test", embed_model="bge-test")


def unit(*axes: int) -> list[float]:
    """axes 자리만 같은 크기인 단위 벡터 — 같은 자리를 나눠 가질수록 가깝다."""
    v = [0.0] * EMBED_DIM
    for a in axes:
        v[a] = 1 / math.sqrt(len(axes))
    return v


def fake_ollama(seen: list | None = None, vec=lambda text: unit(len(text) % 7)):
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        if seen is not None:
            seen.append((str(req.url), body))
        return httpx.Response(200, json={"data": [{"index": i, "embedding": vec(t)} for i, t in enumerate(body["input"])]})
    return httpx.MockTransport(handler)


@pytest.fixture
def notices(db):
    rows = [("s-1", "notice", "동계방학 도서관 운영 안내", "방학 중 도서관은 9시부터 17시까지 엽니다.", date(2026, 10, 10), None, None),
            ("s-2", "notice", "쿼카체육대회 참가 모집", "참가할 학과는 학생회로 알려 주세요.", date(2026, 10, 12), None, None),
            ("s-3", "academic", "긴 글", "가" * 1200, date(2026, 10, 1), None, None),
            ("s-4", "schedule", "쿼카축제", "", None, date(2026, 11, 2), date(2026, 11, 3))]
    for idx, source, title, body, posted, s, e in rows:
        db.add(SchoolNotice(school_id="mjc", source=source, data_idx=idx, title=title, body=body,
                            url=f"https://example.com/{idx}", posted_on=posted, starts_on=s, ends_on=e))
    db.commit()
    yield {n.data_idx: n for n in db.scalars(select(SchoolNotice).where(SchoolNotice.data_idx.like("s-%")))}
    db.execute(delete(SchoolNotice).where(SchoolNotice.data_idx.like("s-%")))      # 조각은 FK로 같이 지워진다
    db.commit()


def put(db, notice, vec, ord=0):
    db.add(SchoolNoticeChunk(notice_id=notice.notice_id, ord=ord, content=notice.title, embedding=vec))
    db.commit()


# ── 벡터 받기 ─────────────────────────────────────────────

def test_embed_posts_openai_shape_and_normalizes():
    seen = []
    out = embed(["가", "나다"], CFG, fake_ollama(seen, vec=lambda t: [3.0, 4.0] + [0.0] * (EMBED_DIM - 2)))
    assert seen == [("http://llm.test/v1/embeddings", {"model": "bge-test", "input": ["가", "나다"]})]
    assert len(out) == 2 and out[0][:2] == pytest.approx([0.6, 0.8])      # 길이 1로 맞춘다


def _embed_request(cfg: Settings) -> tuple[str, str | None]:
    """embed가 부른 주소와 Authorization 머리."""
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(url=str(req.url), auth=req.headers.get("authorization"))
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": unit(0)}]})
    assert embed(["가"], cfg, httpx.MockTransport(handler)) is not None
    return seen["url"], seen["auth"]


def test_embed_uses_its_own_address_and_never_sends_the_chat_key_there():
    """C49 — 챗봇 답변은 FactChat, 임베딩은 맥 Ollama. 챗봇 키는 임베딩 서버로 가지 않는다."""
    cfg = Settings(llm_base_url="http://chat.test/v1", llm_api_key="k-chat", embed_base_url="http://mac.test/v1/", embed_model="bge-test")
    assert _embed_request(cfg) == ("http://mac.test/v1/embeddings", None)
    cfg = Settings(**{**cfg.__dict__, "embed_api_key": "k-embed"})
    assert _embed_request(cfg) == ("http://mac.test/v1/embeddings", "Bearer k-embed")


def test_embed_falls_back_to_the_chat_address_and_key():
    cfg = Settings(llm_base_url="http://chat.test/v1", llm_api_key="k-chat", embed_model="bge-test")
    assert _embed_request(cfg) == ("http://chat.test/v1/embeddings", "Bearer k-chat")


def test_settings_reads_embed_address_from_env():
    s = Settings.from_env({"LLM_BASE_URL": "http://chat.test/v1", "LLM_API_KEY": "k-chat",
                           "EMBED_BASE_URL": "http://mac.test/v1", "EMBED_MODEL": "bge-m3"})
    assert s.embed_endpoint == ("http://mac.test/v1", "") and "k-chat" not in repr(s)
    assert Settings.from_env({"LLM_BASE_URL": "http://chat.test/v1", "LLM_API_KEY": "k-chat"}).embed_endpoint == ("http://chat.test/v1", "k-chat")


@pytest.mark.parametrize("cfg, handler", [
    (Settings(llm_base_url="http://llm.test/v1"), lambda r: httpx.Response(200, json={"data": []})),      # 모델 이름 없음
    (Settings(embed_model="bge-test"), lambda r: httpx.Response(200, json={"data": []})),                 # 주소 없음
    (CFG, lambda r: httpx.Response(500)),
    (CFG, lambda r: (_ for _ in ()).throw(httpx.ConnectError("꺼짐"))),
    (CFG, lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("늦음"))),
    (CFG, lambda r: httpx.Response(200, json={"data": [{"embedding": [1.0, 0.0]}]})),                     # 차원이 다름
    (CFG, lambda r: httpx.Response(200, json={"nope": 1})),
])
def test_embed_returns_none_when_unavailable(cfg, handler):
    assert embed(["가"], cfg, httpx.MockTransport(handler)) is None


# ── 조각내기 · 채우기 (pipeline.notice_embed) ──────────────────────

def test_split_puts_title_on_every_piece():
    assert pe.split("제목", "") == ["제목"]
    assert pe.split("제목", "짧은 본문") == ["제목\n짧은 본문"]
    pieces = pe.split("제목", "가" * 1200)
    assert len(pieces) == 3 and all(p.startswith("제목\n") for p in pieces)
    assert all(len(p) <= len("제목\n") + pe.CHUNK for p in pieces)
    assert sum(len(p) - 3 for p in pieces) == 1200 + 2 * pe.OVERLAP        # 이웃 조각끼리 OVERLAP만큼 겹친다


def test_sync_then_fill_is_repeatable(db, notices):
    ids = [n.notice_id for n in notices.values()]
    count = lambda *where: db.scalar(select(func.count()).select_from(SchoolNoticeChunk).where(SchoolNoticeChunk.notice_id.in_(ids), *where))
    pe.sync_chunks(db, "mjc")
    assert count() == 1 + 1 + 3 + 1                                       # 긴 글만 3조각, 학사일정은 제목 한 조각
    assert count(SchoolNoticeChunk.embedding.is_(None)) == 6
    seen = []
    assert pe.fill(db, CFG, fake_ollama(seen), batch=4) >= 6
    assert count(SchoolNoticeChunk.embedding.is_(None)) == 0
    assert all(len(body["input"]) <= 4 for _, body in seen)               # 묶음 크기
    # 다시 돌리면 바뀐 글만 다시 만든다
    assert pe.sync_chunks(db, "mjc")["chunks_rebuilt"] == 0 and pe.fill(db, CFG, fake_ollama()) == 0
    notices["s-2"].body = "모집이 끝났습니다."
    db.commit()
    assert pe.sync_chunks(db, "mjc")["chunks_rebuilt"] == 1
    assert count(SchoolNoticeChunk.embedding.is_(None)) == 1


def test_fill_stops_when_ollama_is_down(db, notices):
    pe.sync_chunks(db, "mjc")
    with pytest.raises(RuntimeError):
        pe.fill(db, CFG, httpx.MockTransport(lambda r: httpx.Response(500)))


# ── 검색에 합치기 ─────────────────────────────────────────

def test_notice_found_by_meaning_without_shared_letters(db, notices):
    put(db, notices["s-1"], unit(900)); put(db, notices["s-2"], unit(901))
    assert svc.search_notices(db, "mjc", "겨울쉼 열람실", TODAY) == []                        # 글자로는 못 찾는다
    hits = svc.search_notices(db, "mjc", "겨울쉼 열람실", TODAY, qvec=unit(900))
    assert [h.title for h in hits] == ["동계방학 도서관 운영 안내"]                          # 먼 글(s-2)은 안 붙는다


def test_far_vectors_add_nothing(db, notices):
    put(db, notices["s-1"], unit(900, 901, 902, 903))                    # 질문과 0.5 — 기준 아래
    assert svc.search_notices(db, "mjc", "겨울쉼 열람실", TODAY, qvec=unit(900)) == []


def test_meaning_breaks_ties_among_letter_matches(db, notices):
    put(db, notices["s-2"], unit(900))
    hits = svc.search_notices(db, "mjc", "쿼카체육대회 도서관", TODAY, qvec=unit(900))
    assert [h.data_idx for h in hits][:2] == ["s-2", "s-1"]


def test_letter_match_far_in_meaning_is_dropped(db, notices):
    # 「도서관」 글자는 맞지만 뜻이 먼 글(s-2 쪽 질문에서 s-1)은 뺀다 — 흔한 낱말로 끌려온 출처 줄이기
    put(db, notices["s-1"], unit(901)); put(db, notices["s-2"], unit(900))
    assert len(svc.search_notices(db, "mjc", "쿼카체육대회 도서관", TODAY)) == 2
    assert [h.data_idx for h in svc.search_notices(db, "mjc", "쿼카체육대회 도서관", TODAY, qvec=unit(900))] == ["s-2"]


def test_other_school_chunks_are_not_searched(db, notices):
    put(db, notices["s-1"], unit(900))
    assert svc.search_notices(db, "other", "겨울쉼 열람실", TODAY, qvec=unit(900)) == []


def test_schedule_found_by_meaning(db, notices):
    put(db, notices["s-4"], unit(900))
    assert svc.search_schedule(db, "mjc", "쿼카잔치 언제야?", TODAY) == []                    # 「잔치」는 일정 제목에 없다
    assert [h.title for h in svc.search_schedule(db, "mjc", "쿼카잔치 언제야?", TODAY, qvec=unit(900))] == ["쿼카축제"]
    assert svc.search_schedule(db, "mjc", "쿼카잔치 알려줘", TODAY, qvec=unit(900)) == []     # 날짜 낱말이 없으면 일정은 안 붙는다


# ── /chat ────────────────────────────────────────────────

def test_answer_embeds_question_only_with_consent(db, notices):
    from types import SimpleNamespace
    put(db, notices["s-1"], unit(900))
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        if req.url.path.endswith("/embeddings"):
            return httpx.Response(200, json={"data": [{"embedding": unit(900)}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "9시부터 엽니다 [1]."}}]})

    t = httpx.MockTransport(handler)
    no = svc.answer(db, SimpleNamespace(school_id="mjc", consent_ai_at=None), "겨울쉼 열람실", [], TODAY, CFG, t)
    assert (no["reason"], no["sources"], calls) == ("no_consent", [], [])      # 동의가 없으면 질문을 맥으로 보내지 않는다
    yes = svc.answer(db, SimpleNamespace(school_id="mjc", consent_ai_at=TODAY), "겨울쉼 열람실", [], TODAY, CFG, t)
    assert calls == ["/v1/embeddings", "/v1/chat/completions"]
    assert yes["mode"] == "ai" and [s["title"] for s in yes["sources"]] == ["동계방학 도서관 운영 안내"]


def test_answer_falls_back_to_letters_when_embedding_fails(db, notices):
    from types import SimpleNamespace

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/embeddings"):
            raise httpx.ConnectError("꺼짐")
        return httpx.Response(200, json={"choices": [{"message": {"content": "모집 중이에요 [1]."}}]})

    out = svc.answer(db, SimpleNamespace(school_id="mjc", consent_ai_at=TODAY), "쿼카체육대회 알려줘", [], TODAY, CFG,
                     httpx.MockTransport(handler))
    assert out["mode"] == "ai" and out["sources"][0]["title"] == "쿼카체육대회 참가 모집"
