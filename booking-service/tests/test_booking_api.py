from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.booking_models import (
    Booking,
    Resource,
    ResourceType,
    UserRole,
    Workspace,
    WorkspaceMember,
)


@pytest.mark.asyncio
async def test_booking_created_successfully(client, db_session, monkeypatch):
    workspace = Workspace(
        id=uuid4(),
        name="Test Workspace",
        invite_code="TEST1234",
        owner_id="test_user",
    )
    db_session.add(workspace)
    await db_session.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username="test_user",
        user_email="test@example.com",
        role=UserRole.OWNER,
    )
    db_session.add(member)

    resource = Resource(
        id=uuid4(),
        workspace_id=workspace.id,
        name="Test Desk",
        type=ResourceType.DESK,
    )
    db_session.add(resource)

    await db_session.commit()

    mock_delay = Mock()
    fake_task = SimpleNamespace(delay=mock_delay)

    monkeypatch.setattr(
        "app.tasks.send_booking_notification_task",
        fake_task,
    )

    response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(resource.id),
            "start_time": "2026-12-10T10:00:00+00:00",
            "end_time": "2026-12-10T11:00:00+00:00",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["status"] == "booked"
    assert data["title"] is None
    assert data["participants"] is None

    result = await db_session.execute(
        select(Booking).where(Booking.resource_id == resource.id)
    )
    booking = result.scalar_one()

    assert booking.username == "test_user"
    assert booking.user_email == "test@example.com"
    assert booking.start_time == datetime(2026, 12, 10, 10, 0)
    assert booking.end_time == datetime(2026, 12, 10, 11, 0)

    mock_delay.assert_called_once()


@pytest.mark.asyncio
async def test_overlapping_booking_is_rejected(client, db_session, monkeypatch):
    workspace = Workspace(
        id=uuid4(),
        name="Test Workspace",
        invite_code="TEST1234",
        owner_id="test_user",
    )
    db_session.add(workspace)
    await db_session.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username="test_user",
        user_email="test@example.com",
        role=UserRole.OWNER,
    )
    db_session.add(member)

    resource = Resource(
        id=uuid4(),
        workspace_id=workspace.id,
        name="Test Desk",
        type=ResourceType.DESK,
    )
    db_session.add(resource)
    await db_session.commit()

    mock_delay = Mock()
    fake_task = SimpleNamespace(delay=mock_delay)

    monkeypatch.setattr(
        "app.tasks.send_booking_notification_task",
        fake_task,
    )

    booking_data = {
        "resource_id": str(resource.id),
        "start_time": "2026-12-10T10:00:00+00:00",
        "end_time": "2026-12-10T11:00:00+00:00",
    }

    first_response = await client.post(
        "/api/v1/bookings",
        json=booking_data,
    )

    assert first_response.status_code == 201

    overlapping_data = {
        **booking_data,
        "start_time": "2026-12-10T10:30:00+00:00",
        "end_time": "2026-12-10T11:30:00+00:00",
    }

    second_response = await client.post(
        "/api/v1/bookings",
        json=overlapping_data,
    )

    assert second_response.status_code == 400
    assert second_response.json()["detail"] == "Это время занято"

    result = await db_session.execute(
        select(Booking).where(Booking.resource_id == resource.id)
    )
    bookings = result.scalars().all()

    assert len(bookings) == 1
    mock_delay.assert_called_once()


@pytest.mark.asyncio
async def test_adjacent_bookings_are_allowed(client, db_session, monkeypatch):
    workspace = Workspace(
        id=uuid4(),
        name="Test Workspace",
        invite_code="TEST1234",
        owner_id="test_user",
    )
    db_session.add(workspace)
    await db_session.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username="test_user",
        user_email="test@example.com",
        role=UserRole.OWNER,
    )
    db_session.add(member)

    resource = Resource(
        id=uuid4(),
        workspace_id=workspace.id,
        name="Test Desk",
        type=ResourceType.DESK,
    )
    db_session.add(resource)
    await db_session.commit()

    fake_task = SimpleNamespace(delay=Mock())
    monkeypatch.setattr(
        "app.tasks.send_booking_notification_task",
        fake_task,
    )

    first_response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(resource.id),
            "start_time": "2026-12-10T10:00:00+00:00",
            "end_time": "2026-12-10T11:00:00+00:00",
        },
    )

    second_response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(resource.id),
            "start_time": "2026-12-10T11:00:00+00:00",
            "end_time": "2026-12-10T12:00:00+00:00",
        },
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    result = await db_session.execute(
        select(Booking).where(Booking.resource_id == resource.id)
    )
    bookings = result.scalars().all()

    assert len(bookings) == 2


@pytest.mark.asyncio
async def test_non_member_cannot_book_resource(client, db_session):
    workspace = Workspace(
        id=uuid4(),
        name="Private Workspace",
        invite_code="PRIVATE123",
        owner_id="another_user",
    )
    db_session.add(workspace)
    await db_session.flush()

    resource = Resource(
        id=uuid4(),
        workspace_id=workspace.id,
        name="Private Desk",
        type=ResourceType.DESK,
    )
    db_session.add(resource)
    await db_session.commit()

    response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(resource.id),
            "start_time": "2026-12-10T10:00:00+00:00",
            "end_time": "2026-12-10T11:00:00+00:00",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Запрещено"

    result = await db_session.execute(
        select(Booking).where(Booking.resource_id == resource.id)
    )
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_booking_with_nonexistent_resource_returns_404(client, db_session):
    response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(uuid4()),
            "start_time": "2026-12-10T10:00:00+00:00",
            "end_time": "2026-12-10T11:00:00+00:00",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ресурс не найден"

    result = await db_session.execute(select(Booking))
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_room_booking_requires_title_and_participants(
    client,
    db_session,
):
    workspace = Workspace(
        id=uuid4(),
        name="Test Workspace",
        invite_code="ROOM1234",
        owner_id="test_user",
    )
    db_session.add(workspace)
    await db_session.flush()

    member = WorkspaceMember(
        workspace_id=workspace.id,
        username="test_user",
        user_email="test@example.com",
        role=UserRole.OWNER,
    )
    db_session.add(member)

    resource = Resource(
        id=uuid4(),
        workspace_id=workspace.id,
        name="Meeting Room",
        type=ResourceType.ROOM,
    )
    db_session.add(resource)
    await db_session.commit()

    response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(resource.id),
            "start_time": "2026-12-10T10:00:00+00:00",
            "end_time": "2026-12-10T11:00:00+00:00",
        },
    )

    assert response.status_code == 422

    result = await db_session.execute(
        select(Booking).where(Booking.resource_id == resource.id)
    )
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_booking_fails_when_redis_lock_is_busy(
    client,
    db_session,
    monkeypatch,
):
    from app.api.booking import get_redis

    class BusyLock:
        def acquire(self, blocking=False):
            return False

        def release(self):
            pass

    class BusyRedis:
        def lock(self, name, timeout=None):
            return BusyLock()

    from app.main import app

    app.dependency_overrides[get_redis] = lambda: BusyRedis()

    workspace = Workspace(
        id=uuid4(),
        name="Test Workspace",
        invite_code="BUSY1234",
        owner_id="test_user",
    )
    db_session.add(workspace)
    await db_session.flush()

    db_session.add(
        WorkspaceMember(
            workspace_id=workspace.id,
            username="test_user",
            user_email="test@example.com",
            role=UserRole.OWNER,
        )
    )

    resource = Resource(
        id=uuid4(),
        workspace_id=workspace.id,
        name="Test Desk",
        type=ResourceType.DESK,
    )
    db_session.add(resource)
    await db_session.commit()

    response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(resource.id),
            "start_time": "2026-12-10T10:00:00+00:00",
            "end_time": "2026-12-10T11:00:00+00:00",
        },
    )

    assert response.status_code == 409

    result = await db_session.execute(
        select(Booking).where(Booking.resource_id == resource.id)
    )
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_invalid_booking_interval_returns_422(client):
    response = await client.post(
        "/api/v1/bookings",
        json={
            "resource_id": str(uuid4()),
            "start_time": "2026-12-10T11:00:00+00:00",
            "end_time": "2026-12-10T10:00:00+00:00",
        },
    )

    assert response.status_code == 422
