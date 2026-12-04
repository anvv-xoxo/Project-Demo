from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, insert
from sqlalchemy.orm import sessionmaker

import app.db.database as database
import app.main as main
from app.db.database import Base
from app.db.models import AlertRow, UserRow
from app.security import create_access_token, hash_password

_TEST_ADMIN_HASH = hash_password("pytest-only-admin-password")


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[TestClient]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'analytics-test.db'}",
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


def test_analytics_endpoint_returns_aggregates_and_latest_alerts(
    client: TestClient,
) -> None:
    def create_device(name: str, device_type: str, ip_address: str) -> str:
        response = client.post(
            "/devices",
            json={
                "name": name,
                "device_type": device_type,
                "ip_address": ip_address,
                "status": "online",
            },
        )
        assert response.status_code == 201
        return response.json()["device_id"]

    router_id = create_device("router-a", "router", "192.0.2.1")
    switch_id = create_device("switch-b", "switch", "192.0.2.2")
    create_device("server-c", "server", "192.0.2.3")
    router_alert = client.patch(f"/devices/{router_id}/status", json={"status": "offline"})
    assert router_alert.status_code == 200
    assert client.patch(
        f"/devices/{router_id}/status", json={"status": "online"}
    ).status_code == 200
    assert client.patch(
        f"/devices/{router_id}/status", json={"status": "offline"}
    ).status_code == 200
    assert client.patch(
        f"/devices/{switch_id}/status", json={"status": "offline"}
    ).status_code == 200

    response = client.get(
        "/analytics/devices",
        headers={"X-Request-ID": "analytics-test-401"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "analytics-test-401"
    result = response.json()
    assert (result["total_devices"], result["online_count"], result["offline_count"]) == (
        3,
        1,
        2,
    )
    assert result["device_type_counts"] == [
        {"device_type": "router", "total_count": 1, "online_count": 0, "offline_count": 1},
        {"device_type": "server", "total_count": 1, "online_count": 1, "offline_count": 0},
        {"device_type": "switch", "total_count": 1, "online_count": 0, "offline_count": 1},
    ]
    assert result["total_alerts"] == 3
    assert result["repeated_alert_device_count"] == 1
    assert result["attention_device_count"] == 2
    assert result["offline_devices_with_alerts"] == 2
    assert result["repeated_alert_devices"][0]["name"] == "router-a"
    assert result["repeated_alert_devices"][0]["alert_count"] == 2
    assert {row["name"]: row["alert_count"] for row in result["device_alert_counts"]} == {
        "router-a": 2,
        "switch-b": 1,
        "server-c": 0,
    }
    latest_by_device = {
        alert["device_name"]: alert["alert_id"] for alert in result["latest_alerts"]
    }
    assert latest_by_device == {"router-a": 2, "switch-b": 3}


def test_analytics_endpoint_returns_empty_aggregates(client: TestClient) -> None:
    response = client.get("/analytics/devices")

    assert response.status_code == 200
    assert response.json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_type_counts": [],
        "total_alerts": 0,
        "repeated_alert_device_count": 0,
        "attention_device_count": 0,
        "offline_devices_with_alerts": 0,
        "device_alert_counts": [],
        "repeated_alert_devices": [],
        "latest_alerts": [],
    }


def test_latest_alert_is_selected_by_timestamp_not_insertion_order(
    client: TestClient,
) -> None:
    created = client.post(
        "/devices",
        json={
            "name": "timestamp-router",
            "device_type": "router",
            "ip_address": "192.0.2.10",
        },
    )
    assert created.status_code == 201
    device_id = created.json()["device_id"]
    assert client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}
    ).status_code == 200

    with main.engine.begin() as connection:
        connection.execute(
            insert(AlertRow).values(
                device_id=UUID(device_id),
                message="Backdated alert inserted later",
                timestamp=datetime(2000, 1, 1),
            )
        )

    response = client.get("/analytics/devices")

    assert response.status_code == 200
    latest = response.json()["latest_alerts"]
    assert len(latest) == 1
    assert latest[0]["device_id"] == device_id
    assert latest[0]["message"] == "Device is offline"
