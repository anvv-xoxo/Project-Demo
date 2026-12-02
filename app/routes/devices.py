from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
import structlog

from app.db.database import get_session
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummary,
    StatusUpdate,
)
from app.repositories.device_repository import SQLAlchemyDeviceRepository
from app.services.probe import simulate_device_probe
from app.services.device_service import DeviceService

router = APIRouter()
logger = structlog.get_logger(__name__)


def get_device_service(
    session: Session = Depends(get_session, scope="function"),
) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(session))


@router.post("", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
def create_device(
    payload: DeviceCreate,
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    logger.info("device_registration_requested", device_id=str(payload.device_id))
    return device_service.register(payload)


@router.get("", response_model=list[DeviceResponse])
def list_devices(
    device_service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
    return device_service.list()


@router.get("/summary", response_model=DeviceSummary)
def get_device_summary(
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceSummary:
    return device_service.get_device_summary()


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    device_service: DeviceService = Depends(get_device_service),
) -> list[AlertResponse]:
    return device_service.list_alerts()


@router.get("/{device_id}/probe")
async def probe_device(
    device_id: UUID,
    device_service: DeviceService = Depends(get_device_service),
) -> dict[str, str | bool]:
    device_service.get_device(device_id)
    return await simulate_device_probe(str(device_id))


@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(
    device_id: UUID,
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return device_service.get_device(device_id)


@router.patch("/{device_id}/status", response_model=DeviceResponse)
@router.patch("/{device_id}", response_model=DeviceResponse, include_in_schema=False)
def update_device(
    device_id: UUID,
    payload: StatusUpdate,
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return device_service.update_status(device_id, payload.status)
