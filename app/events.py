from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from app.models import AlertResponse

if TYPE_CHECKING:
    from app.repositories.device_repository import DeviceRepository


def create_offline_alert(
    repository: DeviceRepository, device_id: UUID
) -> None:
    repository.save_alert(
        AlertResponse(device_id=device_id, message="Device is offline")
    )