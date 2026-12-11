from fastapi import APIRouter

from app.modules.analytics.api.routes import router as analytics_router

api_router = APIRouter()

api_router.include_router(
    analytics_router,
    prefix="/analytics",
    tags=["Analytics"],
)