import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

@pytest.mark.asyncio
async def test_database_connection(db_session: AsyncSession):
    result = await db_session.execute(text("SELECT 1"))

    assert result.scalar_one() == 1

@pytest.mark.asyncio
async def test_database_current_timestamp(db_session: AsyncSession):
    result = await db_session.execute(
        text("SELECT CURRENT_TIMESTAMP")
    )

    timestamp = result.scalar_one()

    assert timestamp is not None

