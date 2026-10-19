"""grade_eligibility — 등급별 응시 조건 (Q-Net 응시자격별 안내 원문)

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-19
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'grade_eligibility',
        sa.Column('grade', sa.String(16), primary_key=True),
        sa.Column('intro', sa.Text(), nullable=True),
        sa.Column('unrestricted', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('paths', postgresql.JSONB(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column('definitions', postgresql.JSONB(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('text', sa.Text(), nullable=True),
        sa.Column('source_url', sa.Text(), nullable=False),
        sa.Column('source_sha256', sa.String(64), nullable=False),
        sa.Column('checked_at', sa.Date(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('grade_eligibility')
