"""로드맵 교양 정보 — courses.liberal (C43)

교양 교육과정표(DATA-05)에서 온 교양 과목만 {mandatory: 이수구분 교양필수, remote: 원격강좌, note: 안내 문구}.
학과 교과과정표 과목은 NULL. 값은 pipeline.load(liberal.assign)가 채운다. 응답 RoadmapCourse.liberal.

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0012'
down_revision = '0011'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('courses', sa.Column('liberal', postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    op.drop_column('courses', 'liberal')
