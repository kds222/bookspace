import pytest
from sqlalchemy import select

from app.models.user import User as UserModel


async def register_user(
    client,
    username="test_user",
    email="test@example.com",
    password="securepassword123",
):
    return await client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "full_name": "Test User",
            "password": password,
        },
    )


@pytest.mark.asyncio
async def test_register_user_successfully(client):
    response = await register_user(client)

    assert response.status_code == 201
    assert response.json()["message"] == "Пользователь создан успешно"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "duplicate_data",
    [
        {
            "username": "test_user",
            "email": "another@example.com",
        },
        {
            "username": "another_user",
            "email": "test@example.com",
        },
    ],
)
async def test_register_rejects_duplicate_username_or_email(
    client,
    duplicate_data,
):
    first_response = await register_user(client)
    assert first_response.status_code == 201

    response = await register_user(
        client,
        username=duplicate_data["username"],
        email=duplicate_data["email"],
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_login_and_refresh_successfully(client):
    registration = await register_user(client)
    assert registration.status_code == 201

    login = await client.post(
        "/auth/token",
        data={
            "username": "test_user",
            "password": "securepassword123",
        },
    )

    assert login.status_code == 200

    tokens = login.json()
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    refresh = await client.post(
        "/auth/refresh",
        params={"refresh_token": tokens["refresh_token"]},
    )

    assert refresh.status_code == 200
    assert refresh.json()["access_token"]
    assert refresh.json()["refresh_token"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "username,password",
    [
        ("test_user", "wrongpassword"),
        ("unknown_user", "securepassword123"),
    ],
)
async def test_login_rejects_invalid_credentials(
    client,
    username,
    password,
):
    await register_user(client)

    response = await client.post(
        "/auth/token",
        data={
            "username": username,
            "password": password,
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_cannot_be_used_as_access_token(client):
    await register_user(client)

    login = await client.post(
        "/auth/token",
        data={
            "username": "test_user",
            "password": "securepassword123",
        },
    )

    refresh_token = login.json()["refresh_token"]

    response = await client.get(
        "/auth/users/me/",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_disabled_user_cannot_login_or_refresh(
    client,
    db_session,
):
    await register_user(client)

    login = await client.post(
        "/auth/token",
        data={
            "username": "test_user",
            "password": "securepassword123",
        },
    )

    refresh_token = login.json()["refresh_token"]

    result = await db_session.execute(
        select(UserModel).where(UserModel.username == "test_user")
    )
    user = result.scalar_one()

    user.disabled = True
    await db_session.commit()

    login_again = await client.post(
        "/auth/token",
        data={
            "username": "test_user",
            "password": "securepassword123",
        },
    )

    refresh = await client.post(
        "/auth/refresh",
        params={"refresh_token": refresh_token},
    )

    assert login_again.status_code == 400
    assert refresh.status_code == 400
