import asyncio
import os
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)

from app.core.security import get_current_user
from app.db.database import get_db
from app.main import app
from app.models.booking_models import (
    Base,
    Booking,
    Resource,
    ResourceType,
    UserRole,
    Workspace,
    WorkspaceMember,
)


@pytest_asyncio.fixture
async def postgres_engine():
    database_url = os.getenv("BOOKING_TEST_DATABASE_URL")

    if not database_url:
        pytest.skip("BOOKING_TEST_DATABASE_URL is not configured")

    database_name = make_url(database_url).database

    if database_name != "booking_test_db":
        pytest.fail("Concurrency test requires booking_test_db")

    engine = create_async_engine(database_url)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_bookings_for_same_resource(
    postgres_engine,
    monkeypatch,
):
    session_factory = async_sessionmaker(
        postgres_engine,
        expire_on_commit=False,
    )

    async with session_factory() as session:
        workspace = Workspace(
            name="Concurrency Test",
            invite_code="CONCURRENT123",
            owner_id="test_user",
        )
        session.add(workspace)
        await session.flush()

        member = WorkspaceMember(
            workspace_id=workspace.id,
            username="test_user",
            user_email="test@example.com",
            role=UserRole.OWNER,
        )

        resource = Resource(
            workspace_id=workspace.id,
            name="Test Desk",
            type=ResourceType.DESK,
        )

        session.add_all([member, resource])
        await session.commit()

        resource_id = resource.id

    async def override_get_db():
        async with session_factory() as session:
            yield session

    async def override_get_current_user():
        return SimpleNamespace(
            username="test_user",
            email="test@example.com",
        )

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    fake_task = SimpleNamespace(delay=Mock())

    monkeypatch.setattr(
        "app.tasks.send_booking_notification_task",
        fake_task,
    )

    booking_data = {
        "resource_id": str(resource_id),
        "start_time": "2026-12-10T10:00:00+00:00",
        "end_time": "2026-12-10T11:00:00+00:00",
    }

    try:
        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response_a, response_b = await asyncio.gather(
                client.post("/api/v1/bookings", json=booking_data),
                client.post("/api/v1/bookings", json=booking_data),
            )

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)

    assert sorted(
        [
            response_a.status_code,
            response_b.status_code,
        ]
    ) == [201, 409]

    async with session_factory() as session:
        result = await session.execute(
            select(func.count())
            .select_from(Booking)
            .where(Booking.resource_id == resource_id)
        )

        assert result.scalar_one() == 1

    fake_task.delay.assert_called_once()
