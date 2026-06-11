from datetime import datetime, timezone
from uuid import UUID

from pydantic import BaseModel, model_validator, field_validator

from app.models.booking_models import ResourceType


def _ensure_tz(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class WorkspaceCreate(BaseModel):
    name: str


class WorkspaceJoin(BaseModel):
    invite_code: str


class ResourceCreate(BaseModel):
    name: str
    type: ResourceType


class BookingCreate(BaseModel):
    resource_id: UUID
    start_time: datetime
    end_time: datetime
    title: str | None = None
    participants: list[str] | None = None

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def normalize_tz(cls, v):
        if isinstance(v, str):
            v = datetime.fromisoformat(v)
        return _ensure_tz(v)

    @model_validator(mode="after")
    def check_times(self) -> "BookingCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class BookingUserView(BaseModel):
    id: UUID
    start_time: datetime
    end_time: datetime
    username: str
    user_email: str
    title: str | None = None
    participants: list[str] | None = None

    class Config:
        from_attributes = True


class ResourceStatusResponse(BaseModel):
    resource_id: UUID
    name: str
    type: ResourceType
    bookings: list[BookingUserView]


class MyBookingResponse(BaseModel):
    id: UUID
    resource_id: UUID
    resource_name: str
    resource_type: ResourceType
    workspace_id: UUID
    workspace_name: str
    start_time: datetime
    end_time: datetime
    title: str | None = None
    participants: list[str] | None = None
    is_organizer: bool