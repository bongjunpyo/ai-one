"""과목 역량 — 교양 교육과정표의 핵심역량 · 하위역량 · NCS 직업기초능력 · 교양 영역 (DATA-05)

courses.competencies JSONB '{}' — 교양 과목만 채운다: {year, core[], sub[], basic_skills[], area}.
학년도마다 학교 역량 체계가 다르다(2025 4C · 2026 ACT) — year로 구분한다.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-04
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('courses', sa.Column('competencies', postgresql.JSONB(astext_type=sa.Text()),
                                       server_default=sa.text("'{}'::jsonb"), nullable=False))


def downgrade() -> None:
    op.drop_column('courses', 'competencies')
