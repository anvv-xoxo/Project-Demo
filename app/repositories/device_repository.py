from datetime import timezone
from typing import Protocol
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceType,
)


class DeviceRepository(Protocol):
    def add_device(self, payload: DeviceCreate) -> DeviceResponse: ...

    def list_devices(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]: ...

    def get_device(self, device_id: UUID) -> DeviceResponse | None: ...

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None: ...

    def save_alert(self, alert: AlertResponse) -> AlertResponse: ...

    def list_alerts(self) -> list[AlertResponse]: ...


class InMemoryDeviceRepository:
    def __init__(self) -> None:
        self._devices: dict[UUID, DeviceResponse] = {}
        self._alerts: list[AlertResponse] = []

    def add_device(self, payload: DeviceCreate) -> DeviceResponse:
        device = DeviceResponse(**payload.model_dump())
        self._devices[device.device_id] = device.model_copy(deep=True)
        return device.model_copy(deep=True)

    def list_devices(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        search_term = search.strip().casefold() if search else ""
        devices = sorted(self._devices.values(), key=lambda device: device.device_id)
        devices = [
            device
            for device in devices
            if (status is None or device.status == status)
            and (device_type is None or device.device_type == device_type)
            and (
                not search_term
                or search_term in device.name.casefold()
                or search_term in str(device.ip_address).casefold()
            )
        ]
        return [
            device.model_copy(deep=True)
            for device in _paginate(devices, limit=limit, offset=offset)
        ]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        return device.model_copy(deep=True) if device is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        if device is None:
            return None

        updated_device = device.model_copy(update={"status": status}, deep=True)
        self._devices[device_id] = updated_device
        return updated_device.model_copy(deep=True)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        self._alerts.append(alert.model_copy(deep=True))
        return alert.model_copy(deep=True)

    def list_alerts(self) -> list[AlertResponse]:
        return [alert.model_copy(deep=True) for alert in self._alerts]


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add_device(self, payload: DeviceCreate) -> DeviceResponse:
        row = DeviceRow(
            device_id=payload.device_id,
            name=payload.name,
            device_type=payload.device_type,
            ip_address=str(payload.ip_address),
            status=payload.status,
        )
        self.session.add(row)
        self.session.flush()
        return DeviceResponse.model_validate(row)

    def list_devices(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        statement = select(DeviceRow)
        if status is not None:
            statement = statement.where(DeviceRow.status == status)
        if device_type is not None:
            statement = statement.where(DeviceRow.device_type == device_type)
        search_term = search.strip() if search else ""
        if search_term:
            pattern = f"%{search_term}%"
            statement = statement.where(
                or_(
                    DeviceRow.name.ilike(pattern),
                    DeviceRow.ip_address.ilike(pattern),
                )
            )
        statement = statement.order_by(DeviceRow.device_id)
        if offset:
            statement = statement.offset(offset)
        if limit is not None:
            statement = statement.limit(limit)
        rows = self.session.scalars(statement).all()
        return [DeviceResponse.model_validate(row) for row in rows]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        row = self.session.get(DeviceRow, device_id)
        return DeviceResponse.model_validate(row) if row is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        row = self.session.get(DeviceRow, device_id)
        if row is None:
            return None

        row.status = status
        self.session.flush()
        return DeviceResponse.model_validate(row)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        row = AlertRow(
            device_id=alert.device_id,
            message=alert.message,
            timestamp=alert.timestamp,
        )
        self.session.add(row)
        self.session.flush()
        return alert.model_copy(deep=True)

    def list_alerts(self) -> list[AlertResponse]:
        rows = self.session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
        return [
            AlertResponse(
                device_id=row.device_id,
                message=row.message,
                timestamp=(
                    row.timestamp.replace(tzinfo=timezone.utc)
                    if row.timestamp.tzinfo is None
                    else row.timestamp
                ),
            )
            for row in rows
        ]


def _paginate(
    devices: list[DeviceResponse], *, limit: int | None, offset: int
) -> list[DeviceResponse]:
    if limit is None:
        return devices[offset:]
    return devices[offset : offset + limit]
