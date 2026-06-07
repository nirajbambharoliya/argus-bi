from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router
from app.config import get_settings
from app.core.logging import setup_logging
from app.storage.database import init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    await init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    description="Automated BI research reports for public companies.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)
