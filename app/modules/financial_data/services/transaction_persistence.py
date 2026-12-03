from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from app.core.config import settings
from app.modules.financial_data.repositories import TransactionRepository
from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.integration.services.transaction_ingestion import (
    TransactionIngestionService,
)

@dataclass(frozen=True)
class IngestionResult:
    account_id: UUID
    fetched: int
    inserted_or_updated: int
    batches_processed: int

class TransactionPersistenceService:
    def __init__(
        self,
        repository: TransactionRepository,
        ingestion_service: TransactionIngestionService,
        source_system: str | None = None,
        batch_size: int = 500,
    ) -> None:
        if batch_size <= 1:
            raise ValueError("batch_size must be greater than zero.")

        resolved_source = (
            source_system
            if source_system is not None
            else settings.FINTECH_SOURCE_SYSTEM
        )

        if not resolved_source.strip():
            raise ValueError("source_system cannot be empty.")

        self.repository = repository
        self.ingestion_service = ingestion_service
        self.source_system = resolved_source.strip()
        self.batch_size = batch_size

    async def persist_transactions(
        self,
        transactions: Sequence[Transaction],
        account_id: UUID,
    ) -> int:
        """Persist one normalized batch for exactly one account."""
        self._validate_account(transactions, account_id)

        if not transactions:
            return 0

        try:
            affected = await self.repository.upsert_many(
                transactions=transactions,
                source_system=self.source_system,
            )
            await self.repository.session.commit()
            return affected
        except Exception:
            await self.repository.session.rollback()
            raise

    async def ingest_account(
        self,
        account_id: UUID,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> IngestionResult:
        """Fetch, normalize, and persist one account's transactions."""
        batch: list[Transaction] = []
        fetched = 0
        affected = 0
        batches_processed = 0

        try:
            async for transaction in (
                self.ingestion_service.iter_normalized_transactions(
                    account_id=account_id,
                    start_date=start_date,
                    end_date=end_date,
                )
            ):
                self._validate_account([transaction], account_id)
                batch.append(transaction)
                fetched += 1

                if len(batch) >= self.batch_size:
                    affected += await self._persist_batch(batch, account_id)
                    batches_processed += 1
                    batch.clear()

            if batch:
                affected += await self._persist_batch(batch, account_id)
                batches_processed += 1

        except Exception:
            await self.repository.session.rollback()
            raise

        return IngestionResult(
            account_id=account_id,
            fetched=fetched,
            inserted_or_updated=affected,
            batches_processed=batches_processed,
        )

    async def _persist_batch(
        self,
        transactions: Sequence[Transaction],
        account_id: UUID,
    ) -> int:
        return await self.persist_transactions(
            transactions=transactions,
            account_id=account_id,
        )

    @staticmethod
    def _validate_account(
        transactions: Sequence[Transaction],
        account_id: UUID,
    ) -> None:
        for transaction in transactions:
            if transaction.account_id != account_id:
                raise ValueError(
                    "A transaction's account_id does not match "
                    "the requested account."
                )
        