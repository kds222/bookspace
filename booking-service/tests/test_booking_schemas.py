from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.booking_schemas import BookingCreate


def make_booking(start_time: str, end_time: str) -> BookingCreate:
    return BookingCreate.model_validate(
        {
            "resource_id": uuid4(),
            "start_time": start_time,
            "end_time": end_time,
        }
    )


def test_naive_datetime_is_converted_to_utc():
    booking = make_booking(
        "2026-12-10T10:00:00",
        "2026-12-10T11:00:00",
    )

    assert booking.start_time.tzinfo == UTC
    assert booking.end_time.tzinfo == UTC


def test_datetime_with_timezone_is_normalized_to_utc():
    booking = make_booking(
        "2026-12-10T12:00:00+02:00",
        "2026-12-10T13:00:00+02:00",
    )

    assert booking.start_time == datetime(2026, 12, 10, 10, 0, tzinfo=UTC)

    assert booking.end_time == datetime(2026, 12, 10, 11, 0, tzinfo=UTC)


def test_end_time_before_start_time_is_rejected():
    with pytest.raises(ValidationError):
        make_booking(
            "2026-12-10T12:00:00",
            "2026-12-10T11:00:00",
        )


def test_equal_start_and_end_time_is_rejected():
    with pytest.raises(ValidationError):
        make_booking(
            "2026-12-10T10:00:00",
            "2026-12-10T10:00:00",
        )
