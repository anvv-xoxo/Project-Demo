from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from pydantic import BaseModel

from app.models import AlertResponse

if TYPE_CHECKING:
    from app.repositories.device_repository import InMemoryDeviceRepository

logger = logging.getLogger(__name__)


class DeviceEvent(BaseModel):
    event_type: Literal["device.created", "device.updated", "device.deleted"]
    device_id: UUID


def publish_device_event(event: DeviceEvent) -> None:
    logger.info(
        "Device event: %s",
        event.event_type,
        extra={"event_type": event.event_type, "device_id": str(event.device_id)},
    )


def create_offline_alert(
    repository: InMemoryDeviceRepository, device_id: UUID
) -> None:
    repository.save_alert(
        AlertResponse(device_id=device_id, message="Device is offline")
    )