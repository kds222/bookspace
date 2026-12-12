import json
import os
from typing import Annotated, Any

import redis
from fastapi import APIRouter, Depends, HTTPException
from redis.exceptions import LockNotOwnedError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.database import get_db
from app.schemas.booking_schemas import (
    BookingCreate,
    MyBookingResponse,
)
from app.services.booking_service import (
    create_booking_service,
    get_booking_resource_service,
    get_my_bookings_service,
)

router = APIRouter(prefix="/api/v1", tags=["Booking System"])


_redis_pool: redis.ConnectionPool | None = None


def _unpack(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


def get_redis_pool() -> redis.ConnectionPool:
    global _redis_pool
    if _redis_pool is None:
        REDIS_URL = os.getenv("REDIS_URL", "redis://redis_broker:6379/1")
        _redis_pool = redis.ConnectionPool.from_url(REDIS_URL, decode_responses=True)
    return _redis_pool


def get_redis(
    pool: Annotated[redis.ConnectionPool, Depends(get_redis_pool)],
) -> redis.Redis:
    return redis.Redis(connection_pool=pool)


@router.post("/bookings", status_code=201)
async def book_slot(
    payload: BookingCreate,
    current_user: Annotated[Any, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis_client: Annotated[redis.Redis, Depends(get_redis)],
):
    resource = await get_booking_resource_service(
        db,
        payload,
        current_user.username,
    )

    lock_key = f"lock:res:{resource.id}"
    lock = redis_client.lock(lock_key, timeout=5)

    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Попробуйте еще раз")

    try:
        booking, recipients = await create_booking_service(
            db=db,
            payload=payload,
            username=current_user.username,
            user_email=current_user.email,
            resource=resource,
        )

        from app.tasks import send_booking_notification_task

        slot = f"{payload.start_time} — {payload.end_time}"
        if payload.title:
            slot = f"{slot} ({payload.title})"

        send_booking_notification_task.delay(
            recipients,
            current_user.username,
            resource.name,
            slot,
        )

        return {
            "status": "booked",
            "id": str(booking.id),
            "title": booking.title,
            "participants": _unpack(booking.participants),
        }

    finally:
        try:
            lock.release()
        except LockNotOwnedError:
            pass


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
            "participants": _unpack(b.participants),
            "is_organizer": is_organizer,
        }
        for b, is_organizer in bookings
    ]
