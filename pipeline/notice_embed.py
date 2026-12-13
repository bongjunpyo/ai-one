"""공지 · 학사일정 → 조각 + 벡터 (BE-14 · C48). school_notices를 읽어 school_notice_chunks를 채운다.

    python -m pipeline.notice_embed     # pipeline.load 뒤에 돌린다. 다시 돌려도 결과가 같다

벡터는 맥 Ollama(EMBED_BASE_URL — 비면 LLM_BASE_URL — 의 /embeddings, EMBED_MODEL)가 계산한다 — 이 명령은 글을 보내고 받은 값을 넣기만 한다.
글이 바뀐 공지만 조각을 다시 만들고, 벡터가 빈 조각만 채운다. 맥이 꺼져 있으면 멈춘다(검색은 글자만으로 계속 된다).
"""

import os

import httpx
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

from pipeline.env import load_env
from pipeline.load import ROOT
from server.core.settings import Settings
from server.db.models import SchoolNotice, SchoolNoticeChunk
from server.services.embed import embed

CHUNK = 500             # 조각 하나의 본문 글자 수
OVERLAP = 50            # 이웃 조각이 겹치는 글자 수 — 문장이 잘린 자리를 양쪽에서 읽게
BATCH = 32
TIMEOUT = 120.0         # 한 묶음 — 한동안 안 쓴 뒤 첫 호출은 모델을 올리느라 9초쯤 걸린다


def split(title: str, body: str) -> list[str]:
    """제목 + 본문 조각. 어느 조각으로 찾아도 무슨 글인지 알 수 있게 조각마다 제목을 붙인다. 본문이 없으면 제목만."""
    body = (body or "").strip()
    if not body:
        return [title]
    step = CHUNK - OVERLAP
    starts = range(0, max(len(body) - OVERLAP, 1), step)
    return [f"{title}\n{body[s:s + CHUNK]}" for s in starts]


def sync_chunks(db: Session, school: str) -> dict:
    """글과 조각을 맞춘다. 조각 내용이 지금 글과 다르면 그 글의 조각을 지우고 다시 만든다(벡터는 비움)."""
    notices = db.scalars(select(SchoolNotice).where(SchoolNotice.school_id == school)).all()
    have: dict[int, list[str]] = {}
    for c in db.scalars(select(SchoolNoticeChunk).where(SchoolNoticeChunk.notice_id.in_([n.notice_id for n in notices]))
                        .order_by(SchoolNoticeChunk.notice_id, SchoolNoticeChunk.ord)):
        have.setdefault(c.notice_id, []).append(c.content)
    rebuilt = 0
    for n in notices:
        want = split(n.title, n.body)
        if have.get(n.notice_id) == want:
            continue
        db.execute(delete(SchoolNoticeChunk).where(SchoolNoticeChunk.notice_id == n.notice_id))
        db.add_all(SchoolNoticeChunk(notice_id=n.notice_id, ord=i, content=c) for i, c in enumerate(want))
        rebuilt += 1
    db.commit()
    return {"notices": len(notices), "chunks_rebuilt": rebuilt}


def fill(db: Session, cfg: Settings, transport: httpx.BaseTransport | None = None, batch: int = BATCH) -> int:
    """벡터가 빈 조각을 채운다. 채운 수. 벡터를 못 받으면 RuntimeError — 그때까지 채운 것은 남는다."""
    todo = db.scalars(select(SchoolNoticeChunk).where(SchoolNoticeChunk.embedding.is_(None))
                      .order_by(SchoolNoticeChunk.notice_id, SchoolNoticeChunk.ord)).all()
    for i in range(0, len(todo), batch):
        part = todo[i:i + batch]
        vecs = embed([c.content for c in part], cfg, transport, timeout=TIMEOUT)
        if vecs is None:
            raise RuntimeError("벡터를 받지 못했다 — EMBED_BASE_URL(비면 LLM_BASE_URL) · EMBED_MODEL과 맥 Ollama가 켜져 있는지 확인")
        for c, v in zip(part, vecs):
            c.embedding = v
        db.commit()
    return len(todo)


def main() -> None:
    load_env(ROOT / ".env")
    cfg = Settings.from_env()
    with Session(create_engine(os.environ["DATABASE_URL"])) as db:
        stats = sync_chunks(db, "mjc")
        stats["embedded"] = fill(db, cfg)
    print(" · ".join(f"{k} {v}" for k, v in stats.items()))


if __name__ == "__main__":
    main()
