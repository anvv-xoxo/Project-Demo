import asyncio

import pytest
from pydantic import ValidationError

from app.models import AlertResponse, DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.probe import simulate_device_probe
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def service() -> DeviceService:
    return DeviceService(InMemoryDeviceRepository())


def test_device_lifecycle(service: DeviceService) -> None:
    created = service.register(
        DeviceCreate(name="router-1", device_type="router", ip_address="192.168.1.1")
    )

    assert service.list() == [created]
    assert service.get(created.device_id) == created
    updated = service.update_status(created.device_id, "offline")
    assert updated.status == "offline"

    service.delete_device(created.device_id)
    with pytest.raises(DeviceNotFoundError):
        service.get(created.device_id)


def test_get_device_summary_counts_and_sorts_types(service: DeviceService) -> None:
    service.register(
        DeviceCreate(name="router-1", device_type="router", ip_address="192.168.1.1")
    )
    service.register(
        DeviceCreate(name="switch-1", device_type="switch", ip_address="192.168.1.2")
    )
    service.register(
        DeviceCreate(
            name="router-2",
            device_type="router",
            ip_address="192.168.1.3",
            status="offline",
        )
    )

    summary = service.get_device_summary()

    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_get_device_summary_for_empty_repository(service: DeviceService) -> None:
    summary = service.get_device_summary()

    assert summary.total_devices == 0
    assert summary.online_count == 0
    assert summary.offline_count == 0
    assert summary.device_types == []


def test_repository_returns_detached_device_and_alert_copies(
    service: DeviceService,
) -> None:
    device = service.register(
        DeviceCreate(name="sensor-1", device_type="server", ip_address="10.0.0.5")
    )
    fetched = service.get(device.device_id)
    fetched.name = "changed"
    assert service.get(device.device_id).name == "sensor-1"

    alert = AlertResponse(device_id=device.device_id, message="Device is offline")
    service.save_alert(alert)
    listed = service.list_alerts()
    listed[0].message = "changed"
    assert service.list_alerts()[0].message == "Device is offline"


def test_device_create_validates_ipv4() -> None:
    with pytest.raises(ValidationError):
        DeviceCreate(name="invalid", device_type="router", ip_address="not-an-ip")


def test_register_rejects_duplicate_ids(service: DeviceService) -> None:
    device = DeviceCreate(
        name="router-1", device_type="router", ip_address="192.168.1.1"
    )
    service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_status_update_creates_only_one_offline_alert(service: DeviceService) -> None:
    offline = service.register(
        DeviceCreate(
            name="offline-server",
            device_type="server",
            ip_address="10.0.0.1",
            status="offline",
        )
    )
    service.update_status(offline.device_id, "offline")
    assert service.list_alerts() == []

    online = service.register(
        DeviceCreate(name="online-router", device_type="router", ip_address="10.0.0.2")
    )
    service.update_status(online.device_id, "offline")
    service.update_status(online.device_id, "offline")

    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == online.device_id
    assert alerts[0].message == "Device is offline"


def test_simulated_probe_does_not_change_device_or_alerts(
    service: DeviceService,
) -> None:
    device = service.register(
        DeviceCreate(name="router-1", device_type="router", ip_address="192.168.1.1")
    )
    service.update_status(device.device_id, "offline")
    alerts_before_probe = service.list_alerts()

    result = asyncio.run(simulate_device_probe(str(device.device_id)))

    assert result == {
        "device_id": str(device.device_id),
        "reachable": True,
        "simulated": True,
    }
    assert service.get_device(device.device_id).status == "offline"
    assert service.list_alerts() == alerts_before_probe


def test_get_and_update_raise_for_missing_device(service: DeviceService) -> None:
    missing_id = DeviceCreate(
        name="missing", device_type="switch", ip_address="10.0.0.3"
    ).device_id

    with pytest.raises(DeviceNotFoundError):
        service.get_device(missing_id)
    with pytest.raises(DeviceNotFoundError):
        service.update_status(missing_id, "offline")
    with pytest.raises(DeviceNotFoundError):
        service.delete_device(missing_id)
