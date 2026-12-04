import os
import sys

from dotenv import load_dotenv
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.db.models
from app.db.database import Base, SessionLocal, engine
from app.db.models import UserRow
from app.security import hash_password

MIN_PASSWORD_LENGTH = 12


def seed_demo_users(
    session: Session,
    admin_password: str,
    viewer_password: str,
) -> tuple[int, int, int]:
    credentials = (
        ("netpulse-admin", "admin", admin_password),
        ("netpulse-viewer", "viewer", viewer_password),
    )
    for username, _, password in credentials:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise ValueError(
                f"Password for {username} must be at least {MIN_PASSWORD_LENGTH} characters."
            )

    created = 0
    skipped = 0
    for username, role, password in credentials:
        existing = session.scalar(
            select(UserRow.id).where(UserRow.username == username)
        )
        if existing is not None:
            skipped += 1
            continue
        session.add(
            UserRow(
                username=username,
                hashed_password=hash_password(password),
                role=role,
                is_active=True,
            )
        )
        created += 1

    session.flush()
    total = session.scalar(select(func.count(UserRow.id))) or 0
    return created, skipped, total


def main() -> int:
    load_dotenv()
    admin_password = os.getenv("DEMO_ADMIN_PASSWORD", "")
    viewer_password = os.getenv("DEMO_VIEWER_PASSWORD", "")
    if not admin_password or not viewer_password:
        print(
            "Set DEMO_ADMIN_PASSWORD and DEMO_VIEWER_PASSWORD in the ignored local .env file.",
            file=sys.stderr,
        )
        return 2

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        try:
            created, skipped, total = seed_demo_users(
                session, admin_password, viewer_password
            )
            session.commit()
        except ValueError as error:
            session.rollback()
            print(str(error), file=sys.stderr)
            return 2
        except BaseException:
            session.rollback()
            raise

    print(
        f"Created: {created}; already existing: {skipped}; current total: {total}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())