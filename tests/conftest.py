from httpx import ASGITransport, AsyncClient
import pytest
import pytest_asyncio

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.db.session import get_db_session

from app.main import app
from app.main import app as fastapi_app

# @pytest.fixture
# async def client():
#     with TestClient(app) as test_client:
#         yield test_client

    
@pytest.fixture
def app():
    return fastapi_app

@pytest_asyncio.fixture
async def client(app):
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client 

@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
    )

    test_session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False, 
    )

    async with test_session_factory() as session:
        yield session

    await engine.dispose()