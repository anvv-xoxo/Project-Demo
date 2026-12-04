from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import UserRow
from app.security import hash_password, verify_password
from scripts.seed_users import MIN_PASSWORD_LENGTH, seed_demo_users

ADMIN_PASSWORD = "test-seed-admin-password"
VIEWER_PASSWORD = "test-seed-viewer-password"


@pytest.fixture
def test_engine(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'seed-users-test.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_user_seed_is_idempotent_and_hashes_passwords(test_engine) -> None:
    with Session(test_engine) as session:
        assert seed_demo_users(session, ADMIN_PASSWORD, VIEWER_PASSWORD) == (2, 0, 2)
        session.commit()

    with Session(test_engine) as session:
        admin = session.scalar(
            select(UserRow).where(UserRow.username == "netpulse-admin")
        )
        viewer = session.scalar(
            select(UserRow).where(UserRow.username == "netpulse-viewer")
        )
        assert admin.role == "admin" and admin.is_active
        assert viewer.role == "viewer" and viewer.is_active
        assert admin.hashed_password != ADMIN_PASSWORD
        assert viewer.hashed_password != VIEWER_PASSWORD
        assert verify_password(ADMIN_PASSWORD, admin.hashed_password)
        assert verify_password(VIEWER_PASSWORD, viewer.hashed_password)
        assert seed_demo_users(session, "replacement-admin-password", "replacement-viewer-password") == (0, 2, 2)


def test_user_seed_preserves_existing_account_and_requires_long_passwords(
    test_engine,
) -> None:
    learner_hash = hash_password("learner-owned-password")
    with Session(test_engine) as session:
        session.add(
            UserRow(
                username="netpulse-admin",
                hashed_password=learner_hash,
                role="viewer",
                is_active=False,
            )
        )
        session.commit()

        with pytest.raises(ValueError, match="at least"):
            seed_demo_users(session, "short", VIEWER_PASSWORD)
        assert session.query(UserRow).count() == 1

        assert seed_demo_users(session, ADMIN_PASSWORD, VIEWER_PASSWORD) == (1, 1, 2)
        session.commit()
        existing = session.scalar(
            select(UserRow).where(UserRow.username == "netpulse-admin")
        )
        assert existing.hashed_password == learner_hash
        assert existing.role == "viewer"
        assert existing.is_active is False
        assert MIN_PASSWORD_LENGTH == 12