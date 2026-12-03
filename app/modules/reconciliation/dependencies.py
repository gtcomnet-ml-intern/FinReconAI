from collections.abc import AsyncGenerator

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.reconciliation.repositories.reconciliation_repository import (
    ReconciliationRepository,
)
from app.modules.reconciliation.services.reconciliation_persistence import (
    ReconciliationPersistenceService
)

async def get_reconciliation_persistence_service(
    session: AsyncSession = Depends(get_db_session),
) -> ReconciliationPersistenceService:
    repository = ReconciliationRepository(session)

    return ReconciliationPersistenceService(
        repository=repository,
        session=session,
    )