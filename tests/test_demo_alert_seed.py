from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from scripts.seed_demo_alerts import cleanup_demo_alerts, seed_demo_alerts


def test_demo_alert_seed_is_repeatable_and_cleanup_preserves_other_alerts(
    tmp_path: Path,
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'demo-alerts.db'}")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    with session_factory() as session:
        devices = [
            DeviceRow(
                device_id=uuid4(),
                name=name,
                device_type=device_type,
                ip_address=ip_address,
                status="online",
            )
            for name, device_type, ip_address in [
                ("Cisco-Core-Router-01", "router", "192.168.60.11"),
                ("Branch-Router-02", "router", "192.168.60.12"),
                ("App-Server-01", "server", "172.16.60.31"),
            ]
        ]
        session.add_all(devices)
        session.add(AlertRow(device_id=uuid4(), message="Existing learner alert"))
        session.commit()

        assert seed_demo_alerts(session) == (4, 0)
        session.commit()
        assert seed_demo_alerts(session) == (0, 4)
        session.commit()
        assert len(session.scalars(select(AlertRow)).all()) == 5

        assert cleanup_demo_alerts(session) == 4
        session.commit()
        remaining = session.scalars(select(AlertRow)).all()
        assert len(remaining) == 1
        assert remaining[0].message == "Existing learner alert"

    engine.dispose()
