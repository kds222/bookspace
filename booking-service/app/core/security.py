import os
from typing import Annotated

import httpx
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import PyJWTError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="http://localhost:8001/auth/token")

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000")


class User:
    def __init__(self, username: str, email: str):
        self.username = username
        self.email = email


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{AUTH_SERVICE_URL}/auth/jwks")
            response.raise_for_status()
            jwks_data = response.json()

        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")

        jwk_key = None
        for key in jwks_data.get("keys", []):
            if key.get("kid") == kid:
                jwk_key = jwt.PyJWK.from_dict(key)
                break

        if not jwk_key:
            raise credentials_exception

        payload = jwt.decode(
            token,
            jwk_key,
            algorithms=["RS256"],
            options={"verify_aud": False},
        )

        if payload.get("type") != "access":
            raise credentials_exception

        username = payload.get("sub")
        if not username:
            raise credentials_exception

        email = payload.get("email", f"{username}@example.com")
        return User(username=username, email=email)

    except (PyJWTError, httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise credentials_exception from exc
