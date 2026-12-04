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
from app.db.models import DeviceRow, UserRow
from app.routes.devices import DEFAULT_PAGE_SIZE
from app.security import create_access_token, hash_password

_TEST_ADMIN_HASH = hash_password("pytest-only-admin-password")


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
    with test_session_factory() as session:
        session.add(
            UserRow(
                username="pytest-admin",
                hashed_password=_TEST_ADMIN_HASH,
                role="admin",
            )
        )
        session.commit()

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
        headers = {
            "Authorization": f"Bearer {create_access_token('pytest-admin')}"
        }
        with TestClient(main.app, headers=headers) as test_client:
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


def test_register_device_validates_defaults_and_persists(
    client: TestClient,
) -> None:
    response = client.post(
        "/devices",
        json={
            "name": "  dashboard-router  ",
            "device_type": "router",
            "ip_address": "192.168.10.20",
        },
        headers={"X-Request-ID": "register-device-test-401"},
    )

    assert response.status_code == 201
    assert response.headers["X-Request-ID"] == "register-device-test-401"
    created = response.json()
    assert UUID(created["device_id"])
    assert created["name"] == "dashboard-router"
    assert created["device_type"] == "router"
    assert created["ip_address"] == "192.168.10.20"
    assert created["status"] == "online"

    persisted = client.get(f"/devices/{created['device_id']}")
    assert persisted.status_code == 200
    assert persisted.json() == created


def test_register_device_rejects_duplicate_id_with_conflict(
    client: TestClient,
) -> None:
    payload = {
        "device_id": "00000000-0000-0000-0000-000000000123",
        "name": "duplicate-test",
        "device_type": "switch",
        "ip_address": "192.168.10.21",
    }

    assert client.post("/devices", json=payload).status_code == 201
    duplicate = client.post("/devices", json=payload)

    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", ""),
        ("name", "   "),
        ("name", "x" * 101),
        ("device_type", "firewall"),
        ("ip_address", "not-an-ip"),
        ("ip_address", "2001:db8::1"),
    ],
)
def test_register_device_rejects_invalid_registration_fields(
    client: TestClient, field: str, value: str
) -> None:
    payload = {
        "name": "valid-device",
        "device_type": "router",
        "ip_address": "192.168.10.22",
    }
    payload[field] = value

    response = client.post("/devices", json=payload)

    assert response.status_code == 422
    assert "detail" in response.json()
    assert response.headers.get("X-Request-ID")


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


@pytest.mark.parametrize(
    "status,expected_indices",
    [
        ("online", range(0, DEFAULT_PAGE_SIZE + 5, 2)),
        ("offline", range(1, DEFAULT_PAGE_SIZE + 5, 2)),
    ],
)
def test_list_devices_filters_by_status(
    client: TestClient,
    ordered_devices: list[str],
    status: str,
    expected_indices: range,
) -> None:
    response = client.get("/devices", params={"status": status})

    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert [item["device_id"] for item in response.json()] == [
        ordered_devices[index] for index in expected_indices
    ]


@pytest.mark.parametrize(
    "device_type,type_index",
    [("router", 0), ("switch", 1), ("server", 2)],
)
def test_list_devices_filters_by_each_device_type(
    client: TestClient,
    ordered_devices: list[str],
    device_type: str,
    type_index: int,
) -> None:
    response = client.get("/devices", params={"device_type": device_type})

    assert response.status_code == 200
    assert [item["device_id"] for item in response.json()] == [
        ordered_devices[index]
        for index in range(type_index, len(ordered_devices), 3)
    ]


def test_list_devices_search_matches_name_case_insensitively_and_empty_is_list(
    client: TestClient, ordered_devices: list[str]
) -> None:
    by_name = client.get("/devices", params={"search": "RoUtEr-00"})
    assert [item["device_id"] for item in by_name.json()] == [ordered_devices[0]]

    no_matches = client.get(
        "/devices",
        params={"search": "no-device-with-this-name"},
        headers={"X-Request-ID": "empty-device-search-401"},
    )
    assert no_matches.status_code == 200
    assert no_matches.headers["X-Request-ID"] == "empty-device-search-401"
    assert no_matches.json() == []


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
