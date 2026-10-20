"""로그인 · 인증번호 · refresh · 캘린더 (명세 §6 · 계획 C14)

users += password_hash · failed_logins · locked_until
새 표: email_verifications · auth_refresh_tokens · user_events

password_hash는 바로 NOT NULL — 사용자 데이터가 아직 없다(가입 API는 BE-04). 행이 있는 DB면 이 마이그레이션이 멈춘다.

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-20
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('password_hash', sa.String(length=255), nullable=False))
    op.add_column('users', sa.Column('failed_logins', sa.SmallInteger(), server_default=sa.text('0'), nullable=False))
    op.add_column('users', sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True))

    op.create_table('email_verifications',
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('purpose', sa.String(length=16), nullable=False),
    sa.Column('code_hash', sa.String(length=255), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('attempts', sa.SmallInteger(), server_default=sa.text('0'), nullable=False),
    sa.Column('resend_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("purpose IN ('signup','reset_password')", name='ck_email_verifications_purpose'),
    sa.PrimaryKeyConstraint('email', 'purpose')
    )

    op.create_table('auth_refresh_tokens',
    sa.Column('token_id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('token_hash', sa.String(length=255), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('token_id'),
    sa.UniqueConstraint('token_hash')
    )
    op.create_index(op.f('ix_auth_refresh_tokens_user_id'), 'auth_refresh_tokens', ['user_id'], unique=False)

    op.create_table('user_events',
    sa.Column('event_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('cert_id', sa.String(length=64), nullable=True),
    sa.Column('round_id', sa.Integer(), nullable=True),
    sa.Column('round_phase', sa.String(length=16), nullable=True),
    sa.Column('period', postgresql.DATERANGE(), nullable=True),
    sa.Column('key_date', sa.Date(), nullable=True),
    sa.Column('memo', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('cert','project')", name='ck_user_events_kind'),
    sa.CheckConstraint("round_phase IN ('written','practical')", name='ck_user_events_round_phase'),
    sa.CheckConstraint('period IS NOT NULL OR key_date IS NOT NULL', name='ck_user_events_when'),
    sa.CheckConstraint("kind = 'cert' OR (cert_id IS NULL AND round_id IS NULL)", name='ck_user_events_project_no_cert'),
    sa.ForeignKeyConstraint(['cert_id'], ['certifications.cert_id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['round_id'], ['exam_rounds.round_id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('event_id')
    )
    op.create_index(op.f('ix_user_events_user_id'), 'user_events', ['user_id'], unique=False)
    op.create_index('ix_user_events_period', 'user_events', ['period'], unique=False, postgresql_using='gist')


def downgrade() -> None:
    op.drop_index('ix_user_events_period', table_name='user_events', postgresql_using='gist')
    op.drop_index(op.f('ix_user_events_user_id'), table_name='user_events')
    op.drop_table('user_events')
    op.drop_index(op.f('ix_auth_refresh_tokens_user_id'), table_name='auth_refresh_tokens')
    op.drop_table('auth_refresh_tokens')
    op.drop_table('email_verifications')
    op.drop_column('users', 'locked_until')
    op.drop_column('users', 'failed_logins')
    op.drop_column('users', 'password_hash')
