from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.booking_models import ResourceType, UserRole


def _ensure_tz(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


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
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    start_time: datetime
    end_time: datetime
    username: str
    user_email: str
    title: str | None = None
    participants: list[str] | None = None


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


class BookingCreatedResponse(BaseModel):
    status: Literal["booked"]
    id: UUID
    title: str | None
    participants: list[str] | None


class WorkspaceListItem(BaseModel):
    id: UUID
    name: str
    invite_code: str
    members_count: int


class WorkspaceMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    email: str = Field(validation_alias="user_email")
    role: UserRole


class WorkspaceDetailsResponse(BaseModel):
    id: UUID
    name: str
    invite_code: str
    members: list[WorkspaceMemberResponse]
    members_count: int


class WorkspaceCreatedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    invite_code: str


class WorkspaceJoinedResponse(BaseModel):
    status: Literal["joined"]
    workspace_name: str
    workspace_id: UUID


class ResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    type: ResourceType
