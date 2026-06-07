import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import get_settings
from app.core.logging import setup_logging
from app.storage.database import init_db

settings = get_settings()
STATIC_DIR = Path(__file__).parent / "static"
logger = logging.getLogger(__name__)


def _validate_deploy_config() -> None:
    if not os.getenv("RENDER"):
        return

    if "localhost" in settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is missing on Render. Open argus-bi-api → Environment "
            "and link your env group or paste the Neon URL."
        )

    if not settings.database_url.startswith("postgresql+asyncpg://"):
        raise RuntimeError(
            "DATABASE_URL must start with postgresql+asyncpg:// and end with ?ssl=require"
        )

    if settings.redis_url.startswith("redis://localhost"):
        raise RuntimeError(
            "REDIS_URL is missing on Render. Add your Upstash rediss:// URL."
        )


async def _init_db_with_retry(attempts: int = 12, delay: float = 5.0) -> None:
    for attempt in range(1, attempts + 1):
        try:
            await init_db()
            logger.info("database ready")
            return
        except Exception as exc:
            logger.warning(
                "database init attempt %s/%s failed: %s", attempt, attempts, exc
            )
            if attempt == attempts:
                raise
            await asyncio.sleep(delay)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    _validate_deploy_config()
    await _init_db_with_retry()
    yield


app = FastAPI(
    title=settings.app_name,
    description="Automated Business Intelligence research reports for public companies.",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(STATIC_DIR / "index.html")
