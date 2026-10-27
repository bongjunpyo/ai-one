"""학생 인증 — 개인 이메일 가입 + 서류 사진(가림) + 관리자 승인 (C32~C35, BE-12)

users: name(승인된 서류의 이름) · verified_at · is_admin · verify_attempts · verify_attempts_since(하루 5회 창)
새 표: student_verifications — 가린 사진(JPEG)만 두고 승인·반려 때 지운다. 원본 · OCR 원문은 저장하지 않는다.
사용자당 대기(pending) 요청은 1건 — 부분 유니크 인덱스로 두 번 누르기를 막는다.
schools.email_domains는 더 쓰지 않는다(칼럼은 다음 정리 때 삭제).

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-27
"""
from alembic import op
import sqlalchemy as sa


revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('name', sa.Text(), nullable=True))
    op.add_column('users', sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('is_admin', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('users', sa.Column('verify_attempts', sa.SmallInteger(), server_default=sa.text('0'), nullable=False))
    op.add_column('users', sa.Column('verify_attempts_since', sa.DateTime(timezone=True), nullable=True))

    op.create_table('student_verifications',
    sa.Column('verification_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('school_id', sa.String(length=32), nullable=False),
    sa.Column('doc_type', sa.String(length=16), nullable=False),
    sa.Column('claimed_name', sa.Text(), nullable=False),
    sa.Column('school_match', sa.Boolean(), nullable=False),
    sa.Column('name_match', sa.Boolean(), nullable=False),
    sa.Column('masked_image', sa.LargeBinary(), nullable=True),
    sa.Column('status', sa.String(length=16), server_default='pending', nullable=False),
    sa.Column('reject_reason', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('decided_by', sa.Integer(), nullable=True),
    sa.CheckConstraint("doc_type IN ('student_card','enrollment_cert','admission_letter')",
                       name='ck_student_verifications_doc_type'),
    sa.CheckConstraint("status IN ('pending','approved','rejected')", name='ck_student_verifications_status'),
    sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['school_id'], ['schools.school_id']),
    sa.ForeignKeyConstraint(['decided_by'], ['users.user_id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('verification_id')
    )
    op.create_index('ix_student_verifications_user_created', 'student_verifications', ['user_id', 'created_at'])
    op.create_index('ix_student_verifications_pending', 'student_verifications', ['status'],
                    postgresql_where=sa.text("status = 'pending'"))
    op.create_index('uq_verification_pending', 'student_verifications', ['user_id'], unique=True,
                    postgresql_where=sa.text("status = 'pending'"))


def downgrade() -> None:
    op.drop_index('uq_verification_pending', table_name='student_verifications')
    op.drop_index('ix_student_verifications_pending', table_name='student_verifications')
    op.drop_index('ix_student_verifications_user_created', table_name='student_verifications')
    op.drop_table('student_verifications')
    for col in ('verify_attempts_since', 'verify_attempts', 'is_admin', 'verified_at', 'name'):
        op.drop_column('users', col)
