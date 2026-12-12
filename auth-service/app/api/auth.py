from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    DUMMY_HASH,
    REFRESH_TOKEN_EXPIRE_DAYS,
    create_access_token,
    get_current_active_user,
    password_hash,
    refresh_token_decode,
)
from app.db.database import get_db
from app.models.user import User as UserModel
from app.schemas.token import Token
from app.schemas.user import RegisterUser, UserUpdate
from app.schemas.user import User as UserSchema

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/token", response_model=Token)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(UserModel).where(UserModel.username == form_data.username)
    )

    user = result.scalar_one_or_none()
    hashed_password = user.hashed_password if user else DUMMY_HASH
    password_valid = password_hash.verify(
        form_data.password,
        hashed_password,
    )

    if not user or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.disabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    access_token = create_access_token(
        data={"sub": user.username, "email": user.email, "type": "access"},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    refresh_token = create_access_token(
        data={"sub": user.username, "type": "refresh"},
        expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
    )

    return Token(
        access_token=access_token, refresh_token=refresh_token, token_type="bearer"
    )


@router.post("/refresh", response_model=Token)
async def refresh_tokens(
    refresh_token: str, db: Annotated[AsyncSession, Depends(get_db)]
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = refresh_token_decode(refresh_token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate refresh token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub:
        raise credentials_exception

    username: str = sub
    result = await db.execute(select(UserModel).where(UserModel.username == username))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.disabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    new_access_token = create_access_token(
        data={"sub": user.username, "email": user.email, "type": "access"},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    new_refresh_token = create_access_token(
        data={"sub": user.username, "type": "refresh"},
        expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
    )
    return Token(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
    )


@router.get("/users/me/", response_model=UserSchema)
async def read_users_me(
    current_user: Annotated[UserModel, Depends(get_current_active_user)],
):
    return current_user


@router.patch("/users/me/", response_model=UserSchema)
async def update_users_me(
    payload: UserUpdate,
    current_user: Annotated[UserModel, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    db.add(current_user)
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.post("/register", status_code=201)
async def register(
    form_data: RegisterUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(UserModel).where(UserModel.username == form_data.username)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Username already exists",
        )

    result = await db.execute(
        select(UserModel).where(UserModel.email == form_data.email)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail="Email already exists",
        )

    new_user = UserModel(
        username=form_data.username,
        full_name=form_data.full_name,
        email=form_data.email,
        hashed_password=password_hash.hash(form_data.password),
        disabled=False,
    )

    try:
        db.add(new_user)
        await db.commit()

    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists",
        ) from exc

    except Exception:
        await db.rollback()
        raise

    return {"message": "Пользователь создан успешно"}
