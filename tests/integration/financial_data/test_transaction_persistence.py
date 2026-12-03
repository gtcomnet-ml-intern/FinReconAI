from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.modules.financial_data.models import FinancialTransaction
from app.modules.financial_data.repositories import TransactionRepository
from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.financial_data.services import (
    TransactionPersistenceService,
)

class FakeIngestionService:
    def __init__(self, transactions):
        self.transactions = transactions

    async def iter_normalized_transactions(
        self,
        account_id,
        start_date=None,
        end_date=None,
    ):
        for transaction in self.transactions:
            yield transaction

def make_transaction(account_id):
    now = datetime.now(timezone.utc)

    return Transaction(
        id=uuid4(),
        account_id=account_id,
        reference=f"TXN-{uuid4().hex[:8]}",
        amount=Decimal("25000.50"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESSFUL",
        description="Integration test transaction",
        created_at=now,
        updated_at=now,
    )

@pytest.mark.asyncio
async def test_ingestion_persists_transactions_to_database(db_session):
    account_id = uuid4()

    transactions = [
        make_transaction(account_id)
        for _ in range(3)
    ]

    repository = TransactionRepository(db_session)

    service = TransactionPersistenceService(
        repository=repository,
        ingestion_service=FakeIngestionService(transactions),
        source_system="fintech_app",
        batch_size=2,
    )

    result = await service.ingest_account(account_id)

    assert result.fetched == 3
    assert result.inserted_or_updated == 3
    assert result.batches_processed == 2

    query = await db_session.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.account_id == account_id
        )
    )

    saved = list(query.scalars().all())

    assert len(saved) == 3
    assert all(item.source_system == "fintech_app" for item in saved)
    assert all(item.ingested_at is not None for item in saved)


@pytest.mark.asyncio
async def test_repeated_ingestion_does_not_create_duplicates(db_session):
    account_id = uuid4()
    transactions = [
        make_transaction(account_id)
        for _ in range(2)
    ]

    repository = TransactionRepository(db_session)

    service = TransactionPersistenceService(
        repository=repository,
        ingestion_service=FakeIngestionService(transactions),
        source_system="fintech_app",
        batch_size=10,
    )

    first_result = await service.ingest_account(account_id)
    second_result = await service.ingest_account(account_id)

    assert first_result.inserted_or_updated == 2
    assert second_result.inserted_or_updated == 0

    query = await db_session.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.account_id == account_id
        )
    )

    saved = list(query.scalars().all())

    assert len(saved) == 2


@pytest.mark.asyncio
async def test_ingestion_cannot_persist_another_accounts_transaction(
    db_session,
):
    requested_account_id = uuid4()
    other_account_id = uuid4()

    transactions = [
        make_transaction(requested_account_id),
        make_transaction(other_account_id),
    ]

    repository = TransactionRepository(db_session)

    service = TransactionPersistenceService(
        repository=repository,
        ingestion_service=FakeIngestionService(transactions),
        source_system="fintech_app",
        batch_size=10,
    )

    with pytest.raises(ValueError, match="account_id"):
        await service.ingest_account(requested_account_id)

    query = await db_session.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.account_id == requested_account_id
        )
    )

    assert list(query.scalars().all()) == []