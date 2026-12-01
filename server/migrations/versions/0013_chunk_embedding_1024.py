"""공지 조각 임베딩 384 → 1024차원 — 맥 Ollama의 bge-m3 (C48 · BE-14)

me5-small(384, C23) 대신 bge-m3(1024)를 쓴다. 차원이 다른 벡터는 비교할 수 없어서 있던 값은 비우고 칼럼을 바꾼다
(운영 표는 비어 있다 — 벡터를 넣은 적이 없음). 값은 pipeline.notice_embed가 다시 채운다.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-01
"""
from alembic import op


revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None

INDEX = ("CREATE INDEX ix_school_notice_chunks_embedding ON school_notice_chunks "
         "USING hnsw (embedding vector_cosine_ops)")


def _resize(dim: int) -> None:
    op.execute("DROP INDEX IF EXISTS ix_school_notice_chunks_embedding")
    op.execute("UPDATE school_notice_chunks SET embedding = NULL")
    op.execute(f"ALTER TABLE school_notice_chunks ALTER COLUMN embedding TYPE vector({dim})")
    op.execute(INDEX)


def upgrade() -> None:
    _resize(1024)


def downgrade() -> None:
    _resize(384)
