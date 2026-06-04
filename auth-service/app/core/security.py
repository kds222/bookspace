from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from app.schemas.user import UserInDB
import jwt
from pwdlib import PasswordHash
from app.schemas.user import User
from app.db.fake_db import fake_users_db
from app.schemas.token import TokenData
from jwt.exceptions import InvalidTokenError
from typing import Annotated, Optional
from fastapi.security import (
    OAuth2PasswordBearer,
)


import base64
import os

from dotenv import load_dotenv

load_dotenv()
password_hash = PasswordHash.recommended()

PRIVATE_KEY = base64.b64decode(os.getenv("JWT_PRIVATE_KEY")).decode()
PUBLIC_KEY = base64.b64decode(os.getenv("JWT_PUBLIC_KEY")).decode()
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 15))
REFRESH_TOKEN_EXPIRE_DAYS = 7
ALGORITHM = os.getenv("JWT_ALGORITHM", "RS256")
DUMMY_HASH = password_hash.hash("dummypassword")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def verify_password(plain_password, hashed_password):
    return password_hash.verify(plain_password, hashed_password)


def get_password_hash(password):
    return password_hash.hash(password)


def get_user(db, username: str):
    if username in db:
        user_dict = db[username]
        return UserInDB(**user_dict)


def authenticate_user(fake_db, username: str, password: str):
    user = get_user(fake_db, username)
    if not user:
        verify_password(password, DUMMY_HASH)
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user


def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, PRIVATE_KEY, algorithm=ALGORITHM, headers={"kid": "main-key"}
    )
    return encoded_jwt


async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, PUBLIC_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except InvalidTokenError:
        raise credentials_exception
    user = get_user(fake_users_db, username=token_data.username)
    if user is None:
        raise credentials_exception
    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.disabled:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


def refresh_token_decode(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, PRIVATE_KEY, algorithms=[ALGORITHM])

        if payload.get("type") != "refresh":
            return None

        return payload
    except jwt.PyJWTError:
        return None
