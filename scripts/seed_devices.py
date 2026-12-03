import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import Base, SessionLocal, engine
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.device_repository import SQLAlchemyDeviceRepository

DEMO_DEVICES: tuple[dict[str, str], ...] = (
    {"name": "Cisco-Core-Router-01", "device_type": "router", "ip_address": "192.168.60.11", "status": "online"},
    {"name": "Branch-Router-02", "device_type": "router", "ip_address": "192.168.60.12", "status": "offline"},
    {"name": "Office-Router-03", "device_type": "router", "ip_address": "192.168.60.13", "status": "online"},
    {"name": "Edge-Router-04", "device_type": "router", "ip_address": "192.168.60.14", "status": "online"},
    {"name": "Lab-Router-05", "device_type": "router", "ip_address": "192.168.60.15", "status": "offline"},
    {"name": "Cisco-Edge-Switch-01", "device_type": "switch", "ip_address": "10.20.60.21", "status": "online"},
    {"name": "Floor-Switch-02", "device_type": "switch", "ip_address": "10.20.60.22", "status": "online"},
    {"name": "Branch-Switch-03", "device_type": "switch", "ip_address": "10.20.60.23", "status": "offline"},
    {"name": "Lab-Switch-04", "device_type": "switch", "ip_address": "10.20.60.24", "status": "online"},
    {"name": "Access-Switch-05", "device_type": "switch", "ip_address": "10.20.60.25", "status": "online"},
    {"name": "App-Server-01", "device_type": "server", "ip_address": "172.16.60.31", "status": "online"},
    {"name": "Database-Server-02", "device_type": "server", "ip_address": "172.16.60.32", "status": "online"},
    {"name": "Backup-Server-03", "device_type": "server", "ip_address": "172.16.60.33", "status": "offline"},
    {"name": "File-Server-04", "device_type": "server", "ip_address": "172.16.60.34", "status": "online"},
    {"name": "Monitoring-Server-05", "device_type": "server", "ip_address": "172.16.60.35", "status": "online"},
)


def seed_devices(session: Session) -> tuple[int, int]:
    existing_rows = session.scalars(select(DeviceRow)).all()
    existing_names = {row.name for row in existing_rows}
    existing_ips = {row.ip_address for row in existing_rows}
    repository = SQLAlchemyDeviceRepository(session)
    inserted = 0
    skipped = 0

    for data in DEMO_DEVICES:
        if data["name"] in existing_names or data["ip_address"] in existing_ips:
            skipped += 1
            continue

        repository.add_device(DeviceCreate(**data))
        existing_names.add(data["name"])
        existing_ips.add(data["ip_address"])
        inserted += 1

    return inserted, skipped


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        try:
            inserted, skipped = seed_devices(session)
            session.commit()
        except BaseException:
            session.rollback()
            raise

    print(f"Inserted {inserted} demo devices; skipped {skipped} existing records.")


if __name__ == "__main__":
    main()