from __future__ import annotations

from uuid import UUID

import structlog

from app.events import create_offline_alert
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
)
from app.repositories.device_repository import DeviceRepository

logger = structlog.get_logger(__name__)


class DeviceAlreadyExistsError(Exception):
    def __init__(self, device_id: UUID) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} already exists")


class DeviceNotFoundError(Exception):
    def __init__(self, device_id: UUID) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} not found")


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository

    def register(self, payload: DeviceCreate) -> DeviceResponse:
        if self.repository.get_device(payload.device_id) is not None:
            raise DeviceAlreadyExistsError(payload.device_id)
        device = self.repository.add_device(payload)
        logger.info("device_registered", device_id=str(device.device_id))
        return device

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        return self.repository.list_devices(
            status=status,
            device_type=device_type,
            search=search,
            limit=limit,
            offset=offset,
        )

    def get_device_summary(self) -> DeviceSummary:
        devices = self.repository.list_devices()
        status_counts: dict[DeviceStatus, int] = {"online": 0, "offline": 0}
        device_types: set[str] = set()

        for device in devices:
            status_counts[device.status] += 1
            device_types.add(device.device_type)

        return DeviceSummary(
            total_devices=len(devices),
            online_count=status_counts["online"],
            offline_count=status_counts["offline"],
            device_types=sorted(device_types),
        )

    def get_device(self, device_id: UUID) -> DeviceResponse:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def get(self, device_id: UUID) -> DeviceResponse:
        return self.get_device(device_id)

    def update_status(self, device_id: UUID, status: DeviceStatus) -> DeviceResponse:
        current_device = self.repository.get_device(device_id)
        if current_device is None:
            raise DeviceNotFoundError(device_id)

        device = self.repository.update_status(device_id, status)
        if device is None:
            raise DeviceNotFoundError(device_id)

        logger.info(
            "device_status_changed",
            device_id=str(device.device_id),
            status=device.status,
        )
        if current_device.status == "online" and device.status == "offline":
            create_offline_alert(self.repository, device_id)
            logger.info("offline_alert_created", device_id=str(device_id))

        return device

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        return self.repository.save_alert(alert)

    def list_alerts(self) -> list[AlertResponse]:
        return self.repository.list_alerts()