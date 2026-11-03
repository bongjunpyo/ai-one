"""졸업요건에 과정(program) — 일반(regular)과 전공심화(advanced) 2년제를 따로 둔다 (11-02 학교 졸업사정 원칙)

grad_rules.program — 기존 행은 regular. 유니크 키 (school_id, years, entry_year_from) → (school_id, program, years, entry_year_from).
내리면 전공심화 규칙은 지운다(옛 키에서 일반 2년제와 겹친다).

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-02
"""
from alembic import op
import sqlalchemy as sa


revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('grad_rules', sa.Column('program', sa.String(length=16), server_default='regular', nullable=False))
    op.drop_constraint('grad_rules_school_id_years_entry_year_from_key', 'grad_rules', type_='unique')
    op.create_unique_constraint('grad_rules_school_id_program_years_entry_year_from_key', 'grad_rules',
                                ['school_id', 'program', 'years', 'entry_year_from'])


def downgrade() -> None:
    op.execute("DELETE FROM grad_rules WHERE program <> 'regular'")
    op.drop_constraint('grad_rules_school_id_program_years_entry_year_from_key', 'grad_rules', type_='unique')
    op.create_unique_constraint('grad_rules_school_id_years_entry_year_from_key', 'grad_rules',
                                ['school_id', 'years', 'entry_year_from'])
    op.drop_column('grad_rules', 'program')
