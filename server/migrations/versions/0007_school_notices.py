"""학교 공지 · 학사일정 + 검색 (챗봇 C8 · 계획 C23, BE-11의 DB 부분)

확장: pg_trgm(글자 유사도) · vector(pgvector, DB 이미지 pgvector/pgvector:0.8.1-pg16)
새 표: school_notices(글자 검색 GIN) · school_notice_chunks(본문 조각 + vector(384), HNSW cosine)

임베딩 모델은 intfloat/multilingual-e5-small(384차원). 앞 512토큰만 읽어서 본문을 조각낸다.
downgrade는 표만 지우고 확장은 남긴다(다른 DB 객체가 쓸 수 있고, 지우려면 슈퍼유저가 필요).

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-20
"""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')

    op.create_table('school_notices',
    sa.Column('notice_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('school_id', sa.String(length=32), nullable=False),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('data_idx', sa.String(length=64), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('body', sa.Text(), server_default=sa.text("''"), nullable=False),
    sa.Column('url', sa.Text(), nullable=True),
    sa.Column('posted_on', sa.Date(), nullable=True),
    sa.Column('starts_on', sa.Date(), nullable=True),
    sa.Column('ends_on', sa.Date(), nullable=True),
    sa.Column('author', sa.Text(), nullable=True),
    sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("source IN ('notice','academic','scholarship','jobs','schedule')", name='ck_school_notices_source'),
    sa.CheckConstraint('ends_on IS NULL OR starts_on IS NULL OR ends_on >= starts_on', name='ck_school_notices_period'),
    sa.ForeignKeyConstraint(['school_id'], ['schools.school_id']),
    sa.PrimaryKeyConstraint('notice_id'),
    sa.UniqueConstraint('school_id', 'source', 'data_idx', name='uq_school_notices_source_idx')
    )
    op.create_index('ix_school_notices_title_trgm', 'school_notices', ['title'], unique=False,
                    postgresql_using='gin', postgresql_ops={'title': 'gin_trgm_ops'})
    op.create_index('ix_school_notices_body_trgm', 'school_notices', ['body'], unique=False,
                    postgresql_using='gin', postgresql_ops={'body': 'gin_trgm_ops'})

    op.create_table('school_notice_chunks',
    sa.Column('notice_id', sa.Integer(), nullable=False),
    sa.Column('ord', sa.SmallInteger(), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('embedding', Vector(384), nullable=True),
    sa.ForeignKeyConstraint(['notice_id'], ['school_notices.notice_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('notice_id', 'ord')
    )
    op.create_index('ix_school_notice_chunks_embedding', 'school_notice_chunks', ['embedding'], unique=False,
                    postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'})


def downgrade() -> None:
    op.drop_index('ix_school_notice_chunks_embedding', table_name='school_notice_chunks', postgresql_using='hnsw')
    op.drop_table('school_notice_chunks')
    op.drop_index('ix_school_notices_body_trgm', table_name='school_notices', postgresql_using='gin')
    op.drop_index('ix_school_notices_title_trgm', table_name='school_notices', postgresql_using='gin')
    op.drop_table('school_notices')
