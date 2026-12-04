from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
import structlog

from app.auth import get_current_user, require_admin
from app.db.database import get_session
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummary,
    DeviceStatus,
    StatusUpdate,
    DeviceType,
)
from app.repositories.device_repository import SQLAlchemyDeviceRepository
from app.services.probe import simulate_device_probe
from app.services.device_service import DeviceService

router = APIRouter()
logger = structlog.get_logger(__name__)
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def get_device_service(
    session: Session = Depends(get_session, scope="function"),
) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(session))


@router.post(
    "",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_device(
    payload: DeviceCreate,
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    logger.info("device_registration_requested", device_id=str(payload.device_id))
    return device_service.register(payload)


@router.get(
    "", response_model=list[DeviceResponse], dependencies=[Depends(get_current_user)]
)
def list_devices(
    status_filter: DeviceStatus | None = Query(default=None, alias="status"),
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: int | None = Query(default=None, ge=1, le=MAX_PAGE_SIZE),
    offset: int | None = Query(default=None, ge=0),
    device_service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
    effective_limit = limit
    if effective_limit is None and offset is not None:
        effective_limit = DEFAULT_PAGE_SIZE
    return device_service.list(
        status=status_filter,
        device_type=device_type,
        search=search,
        limit=effective_limit,
        offset=offset or 0,
    )


@router.get(
    "/summary",
    response_model=DeviceSummary,
    dependencies=[Depends(get_current_user)],
)
def get_device_summary(
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceSummary:
    return device_service.get_device_summary()


@router.get(
    "/alerts",
    response_model=list[AlertResponse],
    dependencies=[Depends(get_current_user)],
)
def list_alerts(
    device_service: DeviceService = Depends(get_device_service),
) -> list[AlertResponse]:
    return device_service.list_alerts()


@router.get("/{device_id}/probe", dependencies=[Depends(get_current_user)])
async def probe_device(
    device_id: UUID,
    device_service: DeviceService = Depends(get_device_service),
) -> dict[str, str | bool]:
    device_service.get_device(device_id)
    return await simulate_device_probe(str(device_id))


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    dependencies=[Depends(get_current_user)],
)
def get_device(
    device_id: UUID,
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return device_service.get_device(device_id)


@router.patch(
    "/{device_id}/status",
    response_model=DeviceResponse,
    dependencies=[Depends(require_admin)],
)
@router.patch(
    "/{device_id}",
    response_model=DeviceResponse,
    include_in_schema=False,
    dependencies=[Depends(require_admin)],
)
def update_device(
    device_id: UUID,
    payload: StatusUpdate,
    device_service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return device_service.update_status(device_id, payload.status)
