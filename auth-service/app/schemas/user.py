import re

from pydantic import BaseModel, ConfigDict, field_validator


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    username: str
    email: str | None = None
    full_name: str | None = None
    disabled: bool | None = None
    department: str | None = None
    position: str | None = None
    interests: str | None = None


class UserInDB(User):
    hashed_password: str


class RegisterUser(BaseModel):
    username: str
    email: str
    full_name: str | None = None
    password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", v):
            raise ValueError("Invalid email address")
        return v.lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class UserUpdate(BaseModel):
    full_name: str | None = None
    department: str | None = None
    position: str | None = None
    interests: str | None = None
