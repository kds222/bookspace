from contextlib import asynccontextmanager
from typing import cast

from fastapi import FastAPI
from starlette.types import ExceptionHandler

from app.api import booking, workspace
from app.core.exception_handlers import application_exception_handler
from app.core.exceptions import ApplicationError
from app.db.database import engine
from app.models.booking_models import Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    await engine.dispose()


app = FastAPI(
    title="Booking Microservice",
    lifespan=lifespan,
)
app.add_exception_handler(
    ApplicationError,
    cast(ExceptionHandler, application_exception_handler),
)
app.include_router(booking.router)
app.include_router(workspace.router)
