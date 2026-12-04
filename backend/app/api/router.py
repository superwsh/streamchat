from fastapi import APIRouter

from app.api.routes import conversations, health, images, runs

router = APIRouter()
router.include_router(runs.router)
router.include_router(conversations.router)
router.include_router(images.router)
router.include_router(health.router)
