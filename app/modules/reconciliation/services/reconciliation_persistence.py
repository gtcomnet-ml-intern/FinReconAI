from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reconciliation.models import ReconciliationRun
from app.modules.reconciliation.repositories.reconciliation_repository import (
    ReconciliationRepository,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationResult,
)

class ReconciliationPersistenceService:
    def __init__(
        self,
        repository: ReconciliationRepository,
        session: AsyncSession,
    ) -> None:
        self.repository = repository
        self.session = session

    async def persist(
        self,
        result: ReconciliationResult,
    ) -> ReconciliationRun:
        try:
            run = await self.repository.create(result)
            await self.session.commit()
            return run

        except Exception:
            await self.session.rollback()
            raise

    async def get_run(
        self,
        *,
        account_id: UUID,
        reconciliation_id: UUID,
    ) -> ReconciliationRun | None:
        return await self.repository.get_by_id(
            account_id=account_id,
            reconciliation_id=reconciliation_id,
        )