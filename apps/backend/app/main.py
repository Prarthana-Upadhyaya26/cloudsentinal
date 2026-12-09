from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db
from .routers.api import router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()  # MVP: create tables on startup (swap for Alembic migrations later)
    yield


app = FastAPI(title="CloudSentinel API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
