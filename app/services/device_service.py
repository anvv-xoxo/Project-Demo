from __future__ import annotations

from uuid import UUID

from app.events import DeviceEvent, create_offline_alert, publish_device_event
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus
from app.repositories.device_repository import InMemoryDeviceRepository


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: InMemoryDeviceRepository) -> None:
        self.repository = repository

    def register(self, payload: DeviceCreate) -> DeviceResponse:
        if self.repository.get_device(payload.device_id) is not None:
            raise DeviceAlreadyExistsError(f"Device {payload.device_id} already exists")
        device = self.repository.add_device(payload)
        publish_device_event(DeviceEvent(event_type="device.created", device_id=device.device_id))
        return device

    def list(self) -> list[DeviceResponse]:
        return self.repository.list_devices()

    def get(self, device_id: UUID) -> DeviceResponse:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device {device_id} not found")
        return device

    def update_status(self, device_id: UUID, status: DeviceStatus) -> DeviceResponse:
        current_device = self.repository.get_device(device_id)
        if current_device is None:
            raise DeviceNotFoundError(f"Device {device_id} not found")

        device = self.repository.update_status(device_id, status)
        if device is None:
            raise DeviceNotFoundError(f"Device {device_id} not found")

        if current_device.status == "online" and device.status == "offline":
            create_offline_alert(self.repository, device_id)

        publish_device_event(DeviceEvent(event_type="device.updated", device_id=device.device_id))
        return device

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        return self.repository.save_alert(alert)

    def list_alerts(self) -> list[AlertResponse]:
        return self.repository.list_alerts()

    def delete_device(self, device_id: UUID) -> None:
        if not self.repository.delete_device(device_id):
            raise DeviceNotFoundError(f"Device {device_id} not found")
        publish_device_event(DeviceEvent(event_type="device.deleted", device_id=device_id))