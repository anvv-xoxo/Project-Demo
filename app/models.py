from datetime import datetime, timezone
from ipaddress import IPv4Address
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]
DeviceName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
]

class DeviceCreate(BaseModel):
    device_id: UUID = Field(default_factory=uuid4)
    name: DeviceName
    device_type: DeviceType
    ip_address: IPv4Address
    status: DeviceStatus = "online"


class StatusUpdate(BaseModel):
    status: DeviceStatus


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: UUID = Field(default_factory=uuid4)
    name: str
    device_type: DeviceType
    ip_address: IPv4Address
    status: DeviceStatus = "online"


class DeviceSummary(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[DeviceType]


class AlertResponse(BaseModel):
    device_id: UUID
    message: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DeviceTypeAnalytics(BaseModel):
    device_type: DeviceType
    total_count: int
    online_count: int
    offline_count: int


class DeviceAlertCount(BaseModel):
    device_id: UUID
    name: str
    device_type: DeviceType
    status: DeviceStatus
    alert_count: int


class LatestAlert(BaseModel):
    alert_id: int
    device_id: UUID
    device_name: str | None
    message: str
    timestamp: datetime


class DeviceAnalytics(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    device_type_counts: list[DeviceTypeAnalytics]
    total_alerts: int
    repeated_alert_device_count: int
    attention_device_count: int
    offline_devices_with_alerts: int
    device_alert_counts: list[DeviceAlertCount]
    repeated_alert_devices: list[DeviceAlertCount]
    latest_alerts: list[LatestAlert]