"""졸업요건 교양 학점 — grad_rules.liberal_min (C42)

교양 교육과정표(DATA-05)로 교양 과목이 들어와 교양 학점(지정 교양필수 포함)을 판정할 수 있게 됐다.
판정은 judged에 liberal_min이 있는 규칙만(2025 입학부터 — data/schools/mjc.json). 값은 pipeline.load가 채운다.

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-04
"""
from alembic import op
import sqlalchemy as sa


revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('grad_rules', sa.Column('liberal_min', sa.SmallInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column('grad_rules', 'liberal_min')
