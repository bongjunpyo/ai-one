"""certifications.ladder_key — 같은 직무의 기능사 → 산업기사 → 기사 묶음

이름 규칙으로 만든다(pipeline/ladders.py). 단계가 하나뿐인 자격은 NULL.

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-19
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('certifications', sa.Column('ladder_key', sa.Text(), nullable=True))
    op.create_index('ix_certifications_ladder_key', 'certifications', ['ladder_key'])


def downgrade() -> None:
    op.drop_index('ix_certifications_ladder_key', table_name='certifications')
    op.drop_column('certifications', 'ladder_key')
