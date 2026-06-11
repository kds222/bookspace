from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.jwks import router as jwks_router
from app.db.database import engine

from app.models.user import Base 


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all) 
    yield
    await engine.dispose()


app = FastAPI(title="Auth Service", lifespan=lifespan)

app.include_router(auth_router)
app.include_router(jwks_router)


@app.get("/health")
async def health():
    return {"status": "ok"}