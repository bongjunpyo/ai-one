"""BE-12 0008 — 학생 인증 표 · users 새 칼럼 (C32~C35)."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from server.db.models import StudentVerification, User


def make_user(db, email: str = "t1@example.com") -> User:
    u = User(school_id="mjc", dept_id="mjc-itc", email=email, entry_year=2026,
             consent_privacy_at=datetime.now(UTC), password_hash="x")
    db.add(u)
    db.commit()
    return u


def verification(user: User, status: str = "pending") -> StudentVerification:
    return StudentVerification(user_id=user.user_id, school_id="mjc", doc_type="student_card", claimed_name="홍길동",
                               school_match=True, name_match=True, masked_image=b"\xff\xd8\xff", status=status)


def count(db) -> int:
    return db.scalar(select(func.count()).select_from(StudentVerification))


def test_user_new_columns_defaults(db):
    u = make_user(db)
    db.refresh(u)
    assert (u.name, u.verified_at, u.is_admin, u.verify_attempts, u.verify_attempts_since) == (None, None, False, 0, None)


def test_user_delete_cascades_verifications(db):
    u = make_user(db)
    db.add(verification(u))
    db.commit()
    assert count(db) == 1
    db.delete(u)
    db.commit()
    assert count(db) == 0


def test_one_pending_per_user_index(db):
    u = make_user(db)
    db.add_all([verification(u, "rejected"), verification(u, "pending")])
    db.commit()
    db.add(verification(u, "pending"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    assert count(db) == 2
