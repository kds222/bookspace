import json

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.booking_models import (
    Booking,
    Resource,
    ResourceType,
    WorkspaceMember,
)
from app.schemas.booking_schemas import (
    BookingCreate,
)


def _pack(lst: list[str] | None) -> str | None:
    return json.dumps(lst) if lst else None


async def get_booking_resource_service(
    db: AsyncSession,
    payload: BookingCreate,
    username: str,
) -> Resource:
    res_query = await db.execute(
        select(Resource).where(Resource.id == payload.resource_id)
    )
    resource = res_query.scalar_one_or_none()

    if not resource:
        raise HTTPException(404, "Ресурс не найден")

    mem_query = await db.execute(
        select(WorkspaceMember).where(
            and_(
                WorkspaceMember.workspace_id == resource.workspace_id,
                WorkspaceMember.username == username,
            )
        )
    )
    if not mem_query.scalar_one_or_none():
        raise HTTPException(403, "Запрещено")

    if resource.type == ResourceType.ROOM:
        if not payload.title:
            raise HTTPException(422, "название необходимо для meeting rooms")
        if not payload.participants:
            raise HTTPException(422, "для брони переговорной необходимы участники")

    return resource


async def create_booking_service(
    db: AsyncSession,
    payload: BookingCreate,
    username: str,
    user_email: str,
    resource: Resource,
) -> tuple[Booking, list[str]]:
    overlap = await db.execute(
        select(Booking).where(
            and_(
                Booking.resource_id == payload.resource_id,
                Booking.start_time < payload.end_time,
                Booking.end_time > payload.start_time,
            )
        )
    )

    if overlap.scalar_one_or_none():
        raise HTTPException(400, "Это время занято")

    booking = Booking(
        resource_id=payload.resource_id,
        username=username,
        user_email=user_email,
        start_time=payload.start_time,
        end_time=payload.end_time,
        title=payload.title,
        participants=_pack(payload.participants),
    )

    db.add(booking)
    await db.commit()
    await db.refresh(booking)

    emails_q = await db.execute(
        select(WorkspaceMember.user_email).where(
            WorkspaceMember.workspace_id == resource.workspace_id
        )
    )
    recipients = list(emails_q.scalars().all())

    return booking, recipients


async def get_my_bookings_service(
    db: AsyncSession,
    username: str,
) -> list[tuple[Booking, bool]]:
    org_q = await db.execute(
        select(Booking)
        .where(Booking.username == username)
        .options(selectinload(Booking.resource).selectinload(Resource.workspace))
    )
    organizer_bookings = org_q.scalars().all()

    part_q = await db.execute(
        select(Booking)
        .where(
            and_(
                Booking.username != username,
                Booking.participants.contains(username),
            )
        )
        .options(selectinload(Booking.resource).selectinload(Resource.workspace))
    )
    participant_bookings = part_q.scalars().all()

    result = [(booking, True) for booking in organizer_bookings] + [
        (booking, False) for booking in participant_bookings
    ]

    result.sort(key=lambda item: item[0].start_time, reverse=True)

    return result
