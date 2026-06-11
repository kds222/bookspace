import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = os.getenv("BOOKING_DATABASE_URL", "postgresql+asyncpg://user:password@postgres_booking:5432/booking_db")
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://redis_broker:6379/1")
    AUTH_SERVICE_URL: str = os.getenv("AUTH_SERVICE_URL", "http://auth_service:8000")

settings = Settings()