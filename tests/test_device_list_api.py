from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.db.database as database
import app.main as main
from app.db.database import Base
from app.db.models import DeviceRow
from app.routes.devices import DEFAULT_PAGE_SIZE


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[TestClient]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'device-list.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    test_session_factory = sessionmaker(bind=engine, autoflush=False)

    def override_get_session():
        session = test_session_factory()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    monkeypatch.setattr(main, "engine", engine)
    main.app.dependency_overrides[database.get_session] = override_get_session
    try:
        with TestClient(main.app) as test_client:
            yield test_client
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def ordered_devices(client: TestClient) -> list[str]:
    device_ids = []
    for index in range(DEFAULT_PAGE_SIZE + 5):
        device_id = UUID(int=index + 1)
        device_type = ("router", "switch", "server")[index % 3]
        name = f"{device_type}-{index:02}"
        response = client.post(
            "/devices",
            json={
                "device_id": str(device_id),
                "name": name,
                "device_type": device_type,
                "ip_address": f"198.51.100.{index + 1}",
                "status": "offline" if index % 2 else "online",
            },
        )
        assert response.status_code == 201
        device_ids.append(str(device_id))
    return device_ids


def test_list_devices_filters_sorts_and_preserves_list_response(
    client: TestClient, ordered_devices: list[str]
) -> None:
    response = client.get(
        "/devices",
        params={"status": "offline", "device_type": "router", "search": "ROUTER"},
        headers={"X-Request-ID": "device-list-test-401"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "device-list-test-401"
    assert isinstance(response.json(), list)
    assert [item["device_id"] for item in response.json()] == [
        ordered_devices[index] for index in (3, 9, 15, 21)
    ]

    by_ip = client.get("/devices", params={"search": "198.51.100.5"})
    assert [item["device_id"] for item in by_ip.json()] == [ordered_devices[4]]


def test_list_devices_pagination_defaults_and_explicit_limit(
    client: TestClient, ordered_devices: list[str]
) -> None:
    all_devices = client.get("/devices")
    assert [item["device_id"] for item in all_devices.json()] == ordered_devices

    limited = client.get("/devices", params={"limit": 4})
    assert [item["device_id"] for item in limited.json()] == ordered_devices[:4]

    offset_only = client.get("/devices", params={"offset": 2})
    assert len(offset_only.json()) == DEFAULT_PAGE_SIZE
    assert [item["device_id"] for item in offset_only.json()] == ordered_devices[
        2 : 2 + DEFAULT_PAGE_SIZE
    ]


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
    ],
)
def test_list_devices_rejects_invalid_pagination(
    client: TestClient, params: dict[str, int]
) -> None:
    response = client.get(
        "/devices",
        params=params,
        headers={"X-Request-ID": "invalid-list-query-401"},
    )

    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == "invalid-list-query-401"
