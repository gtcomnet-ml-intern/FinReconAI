from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.financial_data.models import FinancialTransaction
from app.modules.financial_data.repositories import TransactionRepository
from app.modules.financial_data.schemas.transaction import Transaction

SOURCE_SYSTEM = "fintech_app"

def make_transaction(
    *,
    account_id=None,
    transaction_id=None,
    amount=Decimal("50000.00"),
    created_at=None,
    updated_at=None,
):
    now = datetime.now(timezone.utc)

    return Transaction(
        id=transaction_id or uuid4(),
        account_id=account_id or uuid4(),
        reference="TXN-001",
        amount=amount,
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESSFUL",
        description="Customer payment",
        created_at=created_at or now,
        updated_at=updated_at or now,
    )

@pytest.fixture
def repository(db_session):
    return TransactionRepository(db_session)


@pytest.mark.asyncio
async def test_create_transaction(repository, db_session):
    transaction = make_transaction()

    saved = await repository.create(
        transaction=transaction,
        source_system=SOURCE_SYSTEM,
    )

    assert saved.id is not None
    assert saved.account_id == transaction.account_id
    assert saved.source_transaction_id == transaction.id
    assert saved.amount == Decimal("50000.00")
    assert saved.source_system == SOURCE_SYSTEM
    assert saved.ingested_at is not None  


@pytest.mark.asyncio
async def test_get_by_id_returns_transaction_for_correct_account(
    repository,
):
    transaction = make_transaction()

    saved = await repository.create(
        transaction,
        SOURCE_SYSTEM,
    )

    result = await repository.get_by_id(
        account_id=transaction.account_id,
        transaction_id=saved.id,
    )

    assert result is not None
    assert result.id == saved.id


@pytest.mark.asyncio
async def test_get_by_id_does_not_return_another_accounts_transaction(
    repository,
):
    transaction = make_transaction()

    saved = await repository.create(
        transaction,
        SOURCE_SYSTEM,
    )

    result = await repository.get_by_id(
        account_id=uuid4(),
        transaction_id=saved.id,
    )

    assert result is None

@pytest.mark.asyncio
async def test_get_by_source_id(repository):
    transaction = make_transaction()

    await repository.create(
        transaction,
        SOURCE_SYSTEM,
    )

    result = await repository.get_by_source_id(
        account_id=transaction.account_id,
        source_system=SOURCE_SYSTEM,
        source_transaction_id=transaction.id,
    )

    assert result is not None
    assert result.source_transaction_id == transaction.id

@pytest.mark.asyncio
async def test_list_by_account_only_returns_own_transactions(
    repository,
):
    account_id = uuid4()

    first = make_transaction(account_id=account_id)
    second = make_transaction(account_id=account_id)
    another_account = make_transaction()

    await repository.upsert_many(
        [first, second, another_account],
        SOURCE_SYSTEM,
    )

    results = await repository.list_by_account(
        account_id=account_id,
    )

    assert len(results) == 2
    assert all(item.account_id == account_id for item in results)

@pytest.mark.asyncio
async def test_list_by_account_supports_pagination(repository):
    account_id = uuid4()

    transactions = [
        make_transaction(account_id=account_id)
        for _ in range(3)
    ]

    await repository.upsert_many(
        transactions,
        SOURCE_SYSTEM,
    )

    first_page = await repository.list_by_account(
        account_id=account_id,
        limit=2,
        offset=0,
    )

    second_page = await repository.list_by_account(
        account_id=account_id,
        limit=2,
        offset=2,
    )

    assert len(first_page) == 2
    assert len(second_page) == 1

@pytest.mark.asyncio
async def test_list_by_account_supports_date_filtering(repository):
    account_id = uuid4()

    now = datetime.now(timezone.utc)

    old_transaction = make_transaction(
        account_id=account_id,
        created_at=now - timedelta(days=10),
    )

    recent_transaction = make_transaction(
        account_id=account_id,
        created_at=now,
    )

    await repository.upsert_many(
        [old_transaction, recent_transaction],
        SOURCE_SYSTEM,
    )

    results = await repository.list_by_account(
        account_id=account_id,
        start_date=now - timedelta(days=1),
    )

    assert len(results) == 1
    assert results[0].source_transaction_id == recent_transaction.id

@pytest.mark.asyncio
async def test_list_by_account_rejects_invalid_limit(repository):
    with pytest.raises(ValueError, match="Limit"):
        await repository.list_by_account(
            account_id=uuid4(),
            limit=0,
        )

@pytest.mark.asyncio
async def test_list_by_account_rejects_invalid_date_range(repository):
    now = datetime.now(timezone.utc)

    with pytest.raises(ValueError, match="start_date"):
        await repository.list_by_account(
            account_id=uuid4(),
            start_date=now,
            end_date=now - timedelta(days=1),
        )

@pytest.mark.asyncio
async def test_upsert_many_inserts_new_transactions(repository):
    transactions = [
        make_transaction(),
        make_transaction(),
    ]

    affected = await repository.upsert_many(
        transactions,
        SOURCE_SYSTEM,
    )

    assert affected == 2

    for transaction in transactions:
        saved = await repository.get_by_source_id(
            account_id=transaction.account_id,
            source_system=SOURCE_SYSTEM,
            source_transaction_id=transaction.id,
        )

        assert saved is not None


@pytest.mark.asyncio
async def test_upsert_many_updates_existing_transaction(repository):
    transaction_id = uuid4()
    account_id = uuid4()

    original = make_transaction(
        account_id=account_id,
        transaction_id=transaction_id,
        amount=Decimal("50000.00"),
    )

    await repository.upsert_many(
        [original],
        SOURCE_SYSTEM,
    )

    updated = original.model_copy(
        update={
            "amount": Decimal("75000.00"),
            "updated_at": original.updated_at + timedelta(minutes=5),
        }
    )

    affected = await repository.upsert_many(
        [updated],
        SOURCE_SYSTEM,
    )

    saved = await repository.get_by_source_id(
        account_id=account_id,
        source_system=SOURCE_SYSTEM,
        source_transaction_id=transaction_id,
    )

    assert affected == 1
    assert saved.amount == Decimal("75000.00")

@pytest.mark.asyncio
async def test_upsert_many_does_not_overwrite_with_stale_data(repository):
    transaction_id = uuid4()
    account_id = uuid4()

    original = make_transaction(
        account_id=account_id,
        transaction_id=transaction_id,
        amount=Decimal("75000.00"),
    )

    await repository.upsert_many(
        [original],
        SOURCE_SYSTEM,
    )

    stale = original.model_copy(
        update={
            "amount": Decimal("30000.00"),
            "updated_at": original.updated_at - timedelta(minutes=5)
        }
    )

    affected = await repository.upsert_many(
        [stale],
        SOURCE_SYSTEM,
    )

    saved = await repository.get_by_source_id(
        account_id=account_id,
        source_system=SOURCE_SYSTEM,
        source_transaction_id=transaction_id,
    )

    assert affected == 0
    assert saved.amount == Decimal("75000.00")

@pytest.mark.asyncio
async def test_upsert_many_rejects_duplicate_identities_in_batch(
    repository,
):
    transaction = make_transaction()

    with pytest.raises(ValueError, match="duplicate"):
        await repository.upsert_many(
            [transaction, transaction],
            SOURCE_SYSTEM,
        )

@pytest.mark.asyncio
async def test_upsert_many_returns_zero_for_empty_batch(repository):
    affected = await repository.upsert_many(
        [],
        SOURCE_SYSTEM,
    )

    assert affected == 0

@pytest.mark.asyncio
async def test_upsert_many_rejects_empty_source_system(repository):
    with pytest.raises(ValueError, match="source_system"):
        await repository.upsert_many(
            [make_transaction()],
            "   ",
        )