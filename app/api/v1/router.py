from fastapi import APIRouter

from app.modules.reconciliation.api.routes import router as reconciliation_router

api_router = APIRouter()

api_router.include_router(reconciliation_router)