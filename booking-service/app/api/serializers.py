import json

from app.models.booking_models import Booking


def unpack_participants(raw: str | None) -> list[str] | None:
    if not raw:
        return None

    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []

    if not isinstance(value, list):
        return []

    if not all(isinstance(item, str) for item in value):
        return []

    return value


def booking_to_view(booking: Booking) -> dict:
    return {
        "id": booking.id,
        "start_time": booking.start_time,
        "end_time": booking.end_time,
        "username": booking.username,
        "user_email": booking.user_email,
        "title": booking.title,
        "participants": unpack_participants(booking.participants),
    }
