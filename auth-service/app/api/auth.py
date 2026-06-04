from datetime import timedelta
from typing import Annotated


from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import (
    OAuth2PasswordBearer,
    OAuth2PasswordRequestForm,
)

from app.core.security import (
    create_access_token,
    password_hash,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from app.db.fake_db import fake_users_db
from app.schemas.user import RegisterUser, User
from app.schemas.token import Token
from app.core.security import (
    authenticate_user,
    get_current_active_user,
    refresh_token_decode,
)

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


@router.post("/token", response_model=Token)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
):
    user = authenticate_user(fake_users_db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "type": "access"},
        expires_delta=access_token_expires,
    )

    refresh_token_expires = timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    refresh_token = create_access_token(
        data={"sub": user.username, "type": "refresh"},
        expires_delta=refresh_token_expires,
    )

    return Token(
        access_token=access_token, refresh_token=refresh_token, token_type="bearer"
    )


@router.post("/refresh", response_model=Token)
async def refresh_tokens(refresh_token: str):
    exception_invalid_token = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = refresh_token_decode(refresh_token)

    if not payload:
        raise exception_invalid_token

    username: str = payload.get("sub")
    if not username or username not in fake_users_db:
        raise HTTPException(status_code=404, detail="User not found")

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    new_access_token = create_access_token(
        data={"sub": username, "type": "access"}, expires_delta=access_token_expires
    )

    new_refresh_token_expires = timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    new_refresh_token = create_access_token(
        data={"sub": username, "type": "refresh"},
        expires_delta=new_refresh_token_expires,
    )

    return Token(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
    )


@router.get("/users/me/")
async def read_users_me(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    return current_user


@router.get("/users/me/items/")
async def read_own_items(
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    return [{"item_id": "Foo", "owner": current_user.username}]


@router.post("/register")
async def register(form_data: Annotated[RegisterUser, Depends()]):
    if form_data.username in fake_users_db:
        raise HTTPException(status_code=400, detail="Username already exists")

    hashed_password = password_hash.hash(form_data.password)

    fake_users_db[form_data.username] = {
        "username": form_data.username,
        "full_name": form_data.full_name,
        "email": form_data.email,
        "hashed_password": hashed_password,
        "disabled": False,
    }

    return {"message": "User created successfully"}


@router.get("/users")
async def return_db():
    return fake_users_db
