from datetime import datetime, timezone
from ipaddress import IPv4Address
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]

class DeviceCreate(BaseModel):
    device_id: UUID = Field(default_factory=uuid4)
    name: str = Field(min_length=1, max_length=100)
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