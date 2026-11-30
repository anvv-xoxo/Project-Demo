import pytest
from pydantic import ValidationError

from app.models import AlertResponse, DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


def test_device_lifecycle() -> None:
    service = DeviceService(InMemoryDeviceRepository())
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


def test_repository_returns_detached_device_and_alert_copies() -> None:
    service = DeviceService(InMemoryDeviceRepository())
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


def test_register_rejects_duplicate_ids() -> None:
    service = DeviceService(InMemoryDeviceRepository())
    device = DeviceCreate(
        name="router-1", device_type="router", ip_address="192.168.1.1"
    )
    service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_status_update_alerts_only_on_online_to_offline(monkeypatch) -> None:
    service = DeviceService(InMemoryDeviceRepository())
    alert_calls: list[tuple[object, object]] = []
    monkeypatch.setattr(
        "app.services.device_service.create_offline_alert",
        lambda repository, device_id: alert_calls.append((repository, device_id)),
    )
    offline = service.register(
        DeviceCreate(
            name="offline-server",
            device_type="server",
            ip_address="10.0.0.1",
            status="offline",
        )
    )
    service.update_status(offline.device_id, "offline")
    assert alert_calls == []

    online = service.register(
        DeviceCreate(name="online-router", device_type="router", ip_address="10.0.0.2")
    )
    service.update_status(online.device_id, "offline")
    service.update_status(online.device_id, "offline")
    assert alert_calls == [(service.repository, online.device_id)]


def test_get_and_update_raise_for_missing_device() -> None:
    service = DeviceService(InMemoryDeviceRepository())
    missing_id = DeviceCreate(
        name="missing", device_type="switch", ip_address="10.0.0.3"
    ).device_id

    with pytest.raises(DeviceNotFoundError):
        service.get(missing_id)
    with pytest.raises(DeviceNotFoundError):
        service.update_status(missing_id, "offline")