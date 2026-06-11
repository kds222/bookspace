import os

import httpx
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="http://localhost:8001/auth/token")

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000")

class _User:
    def __init__(self, username: str, email: str):
        self.username = username
        self.email    = email


async def get_current_user(token: str = Depends(oauth2_scheme)) -> _User:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{AUTH_SERVICE_URL}/auth/jwks")
            jwks_data = response.json()

        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")

        public_key = None
        for key in jwks_data.get("keys", []):
            if key.get("kid") == kid:
                public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key)
                break

        if not public_key:
            raise ValueError("Public key not found in JWKS")

        payload = jwt.decode(
            token, public_key, algorithms=["RS256"],
            options={"verify_aud": False},
        )

        if payload.get("type") != "access":
            raise ValueError("Invalid token type")

        username = payload.get("sub")
        if not username:
            raise ValueError("Token missing identity")

        email = payload.get("email", f"{username}@example.com")
        return _User(username=username, email=email)

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )