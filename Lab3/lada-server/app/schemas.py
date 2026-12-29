from datetime import datetime, time
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    email: str
    password: str = Field(min_length=6)
    display_name: str
    consent_photo: bool = False


class DeviceCreate(BaseModel):
    user_id: UUID
    name: str
    hw_id: str
    kind: str = Field(pattern="^(esp32|emulator)$")


class SessionCreate(BaseModel):
    device_id: UUID


class MeasurementIn(BaseModel):
    measured_at: datetime
    temperature_c: float
    humidity_pct: float
    illuminance_lux: float


class MeasurementBatch(BaseModel):
    session_id: UUID
    items: List[MeasurementIn]


class CareEntryCreate(BaseModel):
    user_id: UUID
    performed_at: datetime
    note: Optional[str] = None
    product_ids: List[UUID] = []


class ObservationCreate(BaseModel):
    user_id: UUID
    observed_at: datetime
    skin_rating: int = Field(ge=1, le=5)
    note: Optional[str] = None


class LoginIn(BaseModel):
    email: str
    password: str


class ReminderCreate(BaseModel):
    title: str
    remind_time: time
    weekdays: List[int] = Field(min_length=1)


class RoleUpdate(BaseModel):
    role: str = Field(pattern="^(user|admin)$")


class ActiveUpdate(BaseModel):
    is_active: bool


class SettingUpdate(BaseModel):
    value: str