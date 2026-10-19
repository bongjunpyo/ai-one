"""exam_rounds.written_reg_extra — 빈자리 추가접수 기간

Q-Net이 한 회차를 정기 접수·추가접수 두 행으로 주던 것을 한 행으로 합치고, 늦은 접수기간을 여기에 둔다.

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-18
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('exam_rounds', sa.Column('written_reg_extra', postgresql.DATERANGE(), nullable=True))


def downgrade() -> None:
    op.drop_column('exam_rounds', 'written_reg_extra')
