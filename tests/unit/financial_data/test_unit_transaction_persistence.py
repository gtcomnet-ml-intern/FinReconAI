from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.financial_data.services import (
    TransactionPersistenceService,
)
from app.modules.financial_data.schemas.transaction import Transaction

def make_transaction(account_id=None):
    now = datetime.now(timezone.utc)

    return Transaction(
        id=uuid4(),
        account_id=account_id or uuid4(),
        reference="TXN-001",
        amount=Decimal("50000.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESSFUL",
        description="Customer payment",
        created_at=now,
        updated_at=now,
    )

class FakeSession:
    def __init__(self):
        self.commit = AsyncMock()
        self.rollback = AsyncMock()

class FakeRepository:
    def __init__(self):
        self.session = FakeSession()
        self.upsert_many = AsyncMock(return_value=1)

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

@pytest.fixture
def account_id():
    return uuid4()

@pytest.fixture
def repository():
    return FakeRepository()

@pytest.fixture
def service(repository):
    return TransactionPersistenceService(
        repository=repository,
        ingestion_service=FakeIngestionService([]),
        source_system="fintech_app",
        batch_size=2,
    )

@pytest.mark.asyncio
async def test_persist_transactions_commits_successfully(
    service,
    repository,
    account_id,
):
    transactions = [
        make_transaction(account_id),
        make_transaction(account_id),
    ]

    affected = await service.persist_transactions(
        transactions,
        account_id,
    )

    assert affected == 1
    repository.upsert_many.assert_awaited_once()
    repository.session.commit.assert_awaited_once()
    repository.session.rollback.assert_not_awaited()

@pytest.mark.asyncio
async def test_persist_transactions_rolls_back_on_failure(
    service,
    repository,
    account_id,
):
    repository.upsert_many.side_effect = RuntimeError("Database failure")

    with pytest.raises(RuntimeError, match="Database failure"):
        await service.persist_transactions(
            [make_transaction(account_id)],
            account_id,
        )

    repository.session.rollback.assert_awaited_once()
    repository.session.commit.assert_not_awaited()

@pytest.mark.asyncio
async def test_persist_transaction_rejects_wrong_account(
    service,
    repository,
    account_id,
):
    transaction = make_transaction(uuid4())

    with pytest.raises(ValueError, match="account_id"):
        await service.persist_transactions(
            [transaction],
            account_id,
        )

    repository.upsert_many.assert_not_awaited()
    repository.session.commit.assert_not_awaited()

@pytest.mark.asyncio
async def test_ingest_account_processes_multiple_batches(
    repository,
    account_id,
):
    transactions = [
        make_transaction(account_id)
        for _ in range(5)
    ]

    ingestion_service = FakeIngestionService(transactions)

    service = TransactionPersistenceService(
        repository=repository,
        ingestion_service=ingestion_service,
        source_system="fintech_app",
        batch_size=2,
    )

    repository.upsert_many.side_effect = [2, 2, 1]

    result = await service.ingest_account(account_id)

    assert result.account_id == account_id
    assert result.fetched == 5
    assert result.inserted_or_updated == 5
    assert result.batches_processed == 3

    assert repository.upsert_many.await_count == 3
    assert repository.session.commit.await_count == 3

@pytest.mark.asyncio
async def test_ingest_account_does_not_persist_wrong_account(
    repository,
    account_id,
):
    transactions = [
        make_transaction(account_id),
        make_transaction(uuid4()),
    ]

    service = TransactionPersistenceService(
        repository=repository,
        ingestion_service=FakeIngestionService(transactions),
        source_system="fintech_app",
        batch_size=10,
    )

    with pytest.raises(ValueError, match="account_id"):
        await service.ingest_account(account_id)

        repository.upsert_many.assert_not_awaited()
        repository.session.rollback.assert_awaited()

@pytest.mark.asyncio
async def test_ingest_account_returns_zero_for_empty_source(
    repository,
    account_id,
):
    service = TransactionPersistenceService(
        repository=repository,
        ingestion_service=FakeIngestionService([]),
        source_system="fintech_app",
        batch_size=2,
    )

    result = await service.ingest_account(account_id)

    assert result.fetched == 0
    assert result.inserted_or_updated == 0
    assert result.batches_processed == 0
    repository.upsert_many.assert_not_awaited()
    repository.session.commit.assert_not_awaited()

def test_persistence_service_rejects_invalid_batch_size(repository):
    with pytest.raises(ValueError, match="batch_size"):
        TransactionPersistenceService(
            repository=repository,
            ingestion_service=FakeIngestionService([]),
            batch_size=0,
        )

