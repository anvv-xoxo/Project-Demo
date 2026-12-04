import asyncio
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

import app.db.database as database
import app.main as main
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from app.models import DeviceCreate
from app.repositories.device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def test_engine(tmp_path: Path) -> Iterator[Engine]:
    database_path = tmp_path / "test-netpulse.db"
    assert database_path.resolve() != Path("netpulse.db").resolve()
    engine = create_engine(f"sqlite:///{database_path}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def test_session_factory(test_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=test_engine, autoflush=False)


@pytest.fixture
def test_session(test_session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with test_session_factory() as session:
        yield session


@pytest.fixture
def sql_service(test_session: Session) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(test_session))


def _device(
    *,
    name: str = "router-test",
    device_type: str = "router",
    ip_address: str = "192.168.1.1",
    status: str = "online",
) -> DeviceCreate:
    return DeviceCreate(
        name=name,
        device_type=device_type,
        ip_address=ip_address,
        status=status,
    )


def test_startup_creates_database_tables(
    monkeypatch: pytest.MonkeyPatch, test_engine: Engine
) -> None:
    Base.metadata.drop_all(test_engine)
    monkeypatch.setattr(main, "engine", test_engine)
    configure_calls = 0
    original_configure_logging = main.configure_logging

    def track_configure_logging() -> None:
        nonlocal configure_calls
        configure_calls += 1
        original_configure_logging()

    monkeypatch.setattr(main, "configure_logging", track_configure_logging)

    async def run_lifespan() -> None:
        async with main.lifespan(main.app):
            pass

    asyncio.run(run_lifespan())

    assert configure_calls == 1
    assert {"devices", "alerts", "users"} <= set(inspect(test_engine).get_table_names())


def test_request_routes_use_function_scoped_sessions() -> None:
    for route in main.app.routes:
        if isinstance(route, APIRoute):
            assert any(
                dependency.call is database.get_session
                and dependency.scope == "function"
                for dependency in route.dependant.dependencies
            ), route.path


def test_device_api_does_not_expose_delete_route() -> None:
    assert not any(
        isinstance(route, APIRoute)
        and "DELETE" in route.methods
        and route.path.startswith("/devices")
        for route in main.app.routes
    )


def test_sql_service_create_read_and_update(sql_service: DeviceService) -> None:
    created = sql_service.register(_device(status="offline"))

    assert sql_service.list() == [created]
    assert sql_service.get_device(created.device_id) == created

    updated = sql_service.update_status(created.device_id, "online")

    assert updated.status == "online"
    assert sql_service.get_device(created.device_id).status == "online"


def test_sql_service_summary_counts_and_sorts_device_types(
    sql_service: DeviceService,
) -> None:
    sql_service.register(_device(name="router-1", device_type="router"))
    sql_service.register(
        _device(
            name="switch-1",
            device_type="switch",
            ip_address="192.168.1.2",
        )
    )
    sql_service.register(
        _device(
            name="router-2",
            device_type="router",
            ip_address="192.168.1.3",
            status="offline",
        )
    )

    summary = sql_service.get_device_summary()

    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_sql_service_rejects_duplicate_device_ids(sql_service: DeviceService) -> None:
    device = _device()
    sql_service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        sql_service.register(device)


def test_sql_service_raises_for_missing_devices(sql_service: DeviceService) -> None:
    missing_id = _device().device_id

    with pytest.raises(DeviceNotFoundError):
        sql_service.get_device(missing_id)
    with pytest.raises(DeviceNotFoundError):
        sql_service.update_status(missing_id, "offline")


def test_sql_service_creates_only_one_alert_per_online_to_offline_transition(
    sql_service: DeviceService,
    test_session: Session,
) -> None:
    device = sql_service.register(_device())

    sql_service.update_status(device.device_id, "offline")
    sql_service.update_status(device.device_id, "offline")

    alerts = sql_service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].message == "Device is offline"
    assert len(test_session.scalars(select(AlertRow)).all()) == 1


def test_device_persists_across_separate_sessions(
    test_session_factory: sessionmaker[Session],
) -> None:
    device = _device()
    with test_session_factory() as first_session:
        service = DeviceService(SQLAlchemyDeviceRepository(first_session))
        service.register(device)
        service.update_status(device.device_id, "offline")
        first_session.commit()

    with test_session_factory() as second_session:
        persisted = DeviceService(SQLAlchemyDeviceRepository(second_session))
        persisted_device = persisted.get_device(device.device_id)
        assert persisted_device.name == device.name
        assert persisted_device.status == "offline"
        assert persisted.list() == [persisted_device]
        assert len(persisted.list_alerts()) == 1


def test_session_commits_rolls_back_and_closes(
    monkeypatch: pytest.MonkeyPatch, test_engine: Engine
) -> None:
    class TrackingSession(Session):
        closed_by_dependency = False

        def close(self) -> None:
            self.closed_by_dependency = True
            super().close()

    monkeypatch.setattr(
        database,
        "SessionLocal",
        sessionmaker(bind=test_engine, class_=TrackingSession),
    )

    committed_id = uuid4()
    session_generator = database.get_session()
    committed_session = next(session_generator)
    committed_session.add(AlertRow(device_id=committed_id, message="committed"))
    with pytest.raises(StopIteration):
        next(session_generator)

    with Session(test_engine) as verification:
        assert verification.scalar(
            select(AlertRow).where(AlertRow.device_id == committed_id)
        ) is not None
    assert committed_session.closed_by_dependency

    rolled_back_id = uuid4()
    session_generator = database.get_session()
    rolled_back_session = next(session_generator)
    rolled_back_session.add(AlertRow(device_id=rolled_back_id, message="rolled back"))
    with pytest.raises(RuntimeError, match="request failed"):
        session_generator.throw(RuntimeError("request failed"))

    with Session(test_engine) as verification:
        assert verification.scalar(
            select(AlertRow).where(AlertRow.device_id == rolled_back_id)
        ) is None
    assert rolled_back_session.closed_by_dependency


def test_offline_status_and_alert_roll_back_together(
    monkeypatch: pytest.MonkeyPatch,
    test_engine: Engine,
    test_session_factory: sessionmaker[Session],
) -> None:
    monkeypatch.setattr(database, "SessionLocal", test_session_factory)

    device = DeviceCreate(
        name="router-rollback",
        device_type="router",
        ip_address="192.168.1.1",
    )
    with test_session_factory() as setup_session:
        setup_session.add(
            DeviceRow(
                device_id=device.device_id,
                name=device.name,
                device_type=device.device_type,
                ip_address=str(device.ip_address),
                status="online",
            )
        )
        setup_session.commit()

    session_generator = database.get_session()
    request_session = next(session_generator)
    service = DeviceService(SQLAlchemyDeviceRepository(request_session))

    service.update_status(device.device_id, "offline")
    assert request_session.get(DeviceRow, device.device_id).status == "offline"
    assert len(request_session.scalars(select(AlertRow)).all()) == 1

    with pytest.raises(RuntimeError, match="failure before commit"):
        session_generator.throw(RuntimeError("failure before commit"))

    with Session(test_engine) as verification:
        persisted_device = verification.get(DeviceRow, device.device_id)
        assert persisted_device is not None
        assert persisted_device.status == "online"
        assert verification.scalars(select(AlertRow)).all() == []
