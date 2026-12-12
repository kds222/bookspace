import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import unpack_participants
from app.core.security import get_current_user
from app.db.database import get_db
from app.schemas.booking_schemas import (
    BookingCreate,
    BookingCreatedResponse,
    MyBookingResponse,
)
from app.services.booking_service import (
    create_booking_service,
    get_my_bookings_service,
)

router = APIRouter(prefix="/api/v1", tags=["Booking System"])

logger = logging.getLogger(__name__)


@router.post(
    "/bookings",
    status_code=201,
    response_model=BookingCreatedResponse,
)
async def book_slot(
    payload: BookingCreate,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    booking, resource, recipients = await create_booking_service(
        db=db,
        payload=payload,
        username=current_user.username,
        user_email=current_user.email,
    )

    slot = f"{payload.start_time} — {payload.end_time}"

    if payload.title:
        slot = f"{slot} ({payload.title})"

    try:
        from app.tasks import send_booking_notification_task

        send_booking_notification_task.delay(
            recipients,
            current_user.username,
            resource.name,
            slot,
        )
    except Exception:
        logger.exception(
            "Failed to enqueue booking notification. Booking ID: %s",
            booking.id,
        )

    return {
        "status": "booked",
        "id": str(booking.id),
        "title": booking.title,
        "participants": unpack_participants(booking.participants),
    }


@router.get("/bookings/my", response_model=list[MyBookingResponse])
async def my_bookings(
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    bookings = await get_my_bookings_service(
        db=db,
        username=current_user.username,
    )

    return [
        {
            "id": str(b.id),
            "resource_id": str(b.resource_id),
            "resource_name": b.resource.name,
            "resource_type": b.resource.type,
            "workspace_id": str(b.resource.workspace_id),
            "workspace_name": (
                b.resource.workspace.name if b.resource.workspace else "—"
            ),
            "start_time": b.start_time,
            "end_time": b.end_time,
            "title": b.title,
            "participants": unpack_participants(b.participants),
            "is_organizer": is_organizer,
        }
        for b, is_organizer in bookings
    ]
