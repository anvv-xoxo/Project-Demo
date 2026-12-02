from tempfile import TemporaryDirectory
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.db.models
from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory(prefix="netpulse-crud-") as directory:
        engine = create_engine(f"sqlite:///{directory}/crud-demo.db")
        Base.metadata.create_all(engine)

        device_id = uuid4()
        with Session(engine) as session:
            device = DeviceRow(
                device_id=device_id,
                name="demo-router",
                device_type="router",
                ip_address="192.168.1.50",
                status="online",
            )
            session.add(device)
            session.commit()
            print(f"Create: added {device.name} to the temporary database.")

            device = session.get(DeviceRow, device_id)
            assert device is not None
            print(f"Read: loaded {device.name} with status {device.status}.")

            device.status = "offline"
            session.commit()
            print(f"Update: changed {device.name} status to {device.status}.")

            session.delete(device)
            session.commit()
            print(f"Delete: removed {device.name} with session.delete().")

        engine.dispose()
        print("The temporary database is removed when the demo exits.")


if __name__ == "__main__":
    main()
