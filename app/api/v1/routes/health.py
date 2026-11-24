from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session 


router = APIRouter(tags=["Health"])

@router.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "application": "FinRecon AI",
    }


@router.get("/health/ready")
async def readiness_check(
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    await session.execute(text("SELECT 1"))

    return {
        "status": "ready",
        "database": "connected",
    }