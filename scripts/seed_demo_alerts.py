import argparse
import sys
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import Base, SessionLocal, engine
from app.db.models import AlertRow, DeviceRow

DEMO_ALERTS: tuple[tuple[str, str], ...] = (
    ("Cisco-Core-Router-01", "[DEMO] Link latency observed"),
    ("Cisco-Core-Router-01", "[DEMO] Packet loss detected"),
    ("Branch-Router-02", "[DEMO] Intermittent connectivity observed"),
    ("App-Server-01", "[DEMO] CPU utilization threshold exceeded"),
)
DEMO_MESSAGES = tuple(message for _, message in DEMO_ALERTS)


def seed_demo_alerts(session: Session) -> tuple[int, int]:
    devices = {
        row.name: row.device_id
        for row in session.scalars(
            select(DeviceRow).where(
                DeviceRow.name.in_({name for name, _ in DEMO_ALERTS})
            )
        ).all()
    }
    missing = sorted({name for name, _ in DEMO_ALERTS} - devices.keys())
    if missing:
        raise ValueError(f"Required demo devices are missing: {', '.join(missing)}")

    existing = {
        (row.device_id, row.message)
        for row in session.scalars(
            select(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES))
        ).all()
    }
    inserted = 0
    skipped = 0
    for device_name, message in DEMO_ALERTS:
        device_id = devices[device_name]
        if (device_id, message) in existing:
            skipped += 1
            continue
        session.add(AlertRow(device_id=device_id, message=message))
        inserted += 1
    session.flush()
    return inserted, skipped


def cleanup_demo_alerts(session: Session) -> int:
    result = session.execute(
        delete(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES))
    )
    return result.rowcount or 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or remove marked NetPulse demo alerts.")
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Remove only the four explicitly marked demo alert messages.",
    )
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        try:
            if args.cleanup:
                removed = cleanup_demo_alerts(session)
                session.commit()
                print(f"Removed {removed} marked demo alerts.")
            else:
                inserted, skipped = seed_demo_alerts(session)
                session.commit()
                print(f"Inserted {inserted} demo alerts; skipped {skipped} existing alerts.")
        except BaseException:
            session.rollback()
            raise


if __name__ == "__main__":
    main()
