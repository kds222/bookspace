from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import booking, workspace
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

app.include_router(booking.router)
app.include_router(workspace.router)
