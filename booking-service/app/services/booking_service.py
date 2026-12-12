import json

from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from app.models.booking_models import (
    Booking,
    Resource,
    ResourceType,
    WorkspaceMember,
)
from app.schemas.booking_schemas import BookingCreate


def _pack(lst: list[str] | None) -> str | None:
    return json.dumps(lst) if lst else None


def unpack_participants(raw: str | None) -> list[str] | None:
    if not raw:
        return None

    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []

    if not isinstance(value, list):
        return []

    return value


async def create_booking_service(
    db: AsyncSession,
    payload: BookingCreate,
    username: str,
    user_email: str,
) -> tuple[Booking, Resource, list[str]]:
    try:
        resource_query = await db.execute(
            select(Resource).where(Resource.id == payload.resource_id).with_for_update()
        )
        resource = resource_query.scalar_one_or_none()

        if not resource:
            raise NotFoundError("Ресурс не найден")

        member_query = await db.execute(
            select(WorkspaceMember).where(
                and_(
                    WorkspaceMember.workspace_id == resource.workspace_id,
                    WorkspaceMember.username == username,
                )
            )
        )

        if not member_query.scalar_one_or_none():
            raise ForbiddenError("Запрещено")

        if resource.type == ResourceType.ROOM:
            if not payload.title:
                raise ValidationError(
                    "Название необходимо для бронирования переговорной"
                )

            if not payload.participants:
                raise ValidationError(
                    "Для бронирования переговорной необходимы участники"
                )

        overlap = await db.execute(
            select(Booking).where(
                and_(
                    Booking.resource_id == resource.id,
                    Booking.start_time < payload.end_time,
                    Booking.end_time > payload.start_time,
                )
            )
        )

        if overlap.scalar_one_or_none():
            raise ConflictError("Это время занято")

        emails_query = await db.execute(
            select(WorkspaceMember.user_email).where(
                WorkspaceMember.workspace_id == resource.workspace_id
            )
        )
        recipients = list(emails_query.scalars().all())

        booking = Booking(
            resource_id=resource.id,
            username=username,
            user_email=user_email,
            start_time=payload.start_time,
            end_time=payload.end_time,
            title=payload.title,
            participants=_pack(payload.participants),
        )

        db.add(booking)
        await db.flush()
        await db.commit()

        return booking, resource, recipients

    except IntegrityError as exc:
        await db.rollback()
        raise ConflictError(
            "Не удалось создать бронирование из-за конфликта данных"
        ) from exc

    except Exception:
        await db.rollback()
        raise


async def get_my_bookings_service(
    db: AsyncSession,
    username: str,
) -> list[tuple[Booking, bool]]:
    booking_options = selectinload(Booking.resource).selectinload(Resource.workspace)

    org_q = await db.execute(
        select(Booking).where(Booking.username == username).options(booking_options)
    )

    organizer_bookings = org_q.scalars().all()

    part_q = await db.execute(
        select(Booking)
        .where(
            and_(
                Booking.username != username,
                Booking.participants.is_not(None),
            )
        )
        .options(booking_options)
    )

    participant_candidates = part_q.scalars().all()

    participant_bookings = [
        booking
        for booking in participant_candidates
        if username in (unpack_participants(booking.participants) or [])
    ]

    result = [(booking, True) for booking in organizer_bookings] + [
        (booking, False) for booking in participant_bookings
    ]

    result.sort(key=lambda item: item[0].start_time, reverse=True)

    return result
