from contextlib import asynccontextmanager
from fastapi import APIRouter
from fastapi import FastAPI

from app.api.v1.routes.health import router as health_router
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging
from app.db.session import engine
from app.api.v1.router import api_router
from app.core.exception_handlers import register_exception_handlers

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.include_router(
    health_router,
    prefix="/api/v1",
)

app.include_router(api_router, prefix="/api/v1")

@app.get("/")
async def root() -> dict[str, str]:
    return {
        "message": "Welcome to FinRecon AI",
        "version": settings.APP_VERSION,
    }

register_exception_handlers(app)