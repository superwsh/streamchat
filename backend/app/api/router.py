from fastapi import APIRouter

from app.api.routes import health, images, runs

router = APIRouter()
router.include_router(runs.router)
router.include_router(images.router)
router.include_router(health.router)
