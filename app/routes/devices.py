from uuid import UUID

from fastapi import APIRouter, Response, status

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummary,
    StatusUpdate,
)
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.probe import simulate_device_probe
from app.services.device_service import DeviceService

router = APIRouter()
device_service = DeviceService(InMemoryDeviceRepository())


@router.post("", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
def create_device(payload: DeviceCreate) -> DeviceResponse:
    return device_service.register(payload)


@router.get("", response_model=list[DeviceResponse])
def list_devices() -> list[DeviceResponse]:
    return device_service.list()


@router.get("/summary", response_model=DeviceSummary)
def get_device_summary() -> DeviceSummary:
    return device_service.get_device_summary()


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts() -> list[AlertResponse]:
    return device_service.list_alerts()


@router.get("/{device_id}/probe")
async def probe_device(device_id: UUID) -> dict[str, str | bool]:
    device_service.get_device(device_id)
    return await simulate_device_probe(str(device_id))


@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(device_id: UUID) -> DeviceResponse:
    return device_service.get_device(device_id)


@router.patch("/{device_id}", response_model=DeviceResponse)
def update_device(device_id: UUID, payload: StatusUpdate) -> DeviceResponse:
    return device_service.update_status(device_id, payload.status)


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: UUID) -> Response:
    device_service.delete_device(device_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)