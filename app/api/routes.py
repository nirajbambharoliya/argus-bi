from fastapi import APIRouter

from app.api import health, reports

router = APIRouter()
router.include_router(health.router)
router.include_router(reports.router)
