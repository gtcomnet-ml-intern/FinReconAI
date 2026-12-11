from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest 

from app.modules.analytics.repositories.analytics_repository import (
    AnalyticsRepository,
)
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.financial_data.models.transaction import FinancialTransaction


def make_transaction(
    *,
    account_id,
    created_at,
    amount="1000.00",
    transaction_type="CREDIT",
    currency="NGN",
    status="SUCCESSFUL",
):
    return FinancialTransaction(
        account_id=account_id,
        source_system="fintech_app",
        source_transaction_id=uuid4(),
        reference=f"REF-{uuid4().hex[:12]}",
        amount=Decimal(amount),
        currency=currency,
        transaction_type=transaction_type,
        status=status,
        description="Analytics repository test",
        created_at=created_at,
        updated_at=created_at,
    )

@pytest.fixture
def period():
    return AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )

@pytest.mark.asyncio
async def test_get_transactions_for_period_returns_account_transactions(
    db_session,
    period,
):
    account_id = uuid4()

    first = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 5, tzinfo=timezone.utc),
    )

    second = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 15, tzinfo=timezone.utc),
    )

    db_session.add_all([first, second])
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = await repository.get_transactions_for_period(
        account_id=account_id,
        period=period,
    )

    assert len(result) == 2
    assert {item.id for item in result} == {first.id, second.id}


@pytest.mark.asyncio
async def test_get_transactions_for_period_excludes_other_accounts(
    db_session,
    period,
):
    account_id = uuid4()
    another_account_id = uuid4()

    own_transaction = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 10, tzinfo=timezone.utc),
    )
    other_transaction = make_transaction(
        account_id=another_account_id,
        created_at=datetime(2026, 11, 10, tzinfo=timezone.utc),
    )

    db_session.add_all([own_transaction, other_transaction])
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = await repository.get_transactions_for_period(
        account_id=account_id,
        period=period,
    )

    assert len(result) == 1
    assert result[0].id == own_transaction.id
    assert result[0].account_id == account_id

@pytest.mark.asyncio
async def test_get_transactions_for_period_includes_start_boundary(
    db_session,
    period,
):
    account_id = uuid4()

    transaction = make_transaction(
        account_id=account_id,
        created_at=period.start_at,
    )

    db_session.add(transaction)
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = await repository.get_transactions_for_period(
        account_id=account_id,
        period=period,
    )

    assert len(result) == 1
    assert result[0].id == transaction.id 


@pytest.mark.asyncio
async def test_get_transactions_for_period_excludes_end_boundary(
    db_session,
    period,
):
    account_id = uuid4()

    transaction = make_transaction(
        account_id=account_id,
        created_at=period.end_at,
    )

    db_session.add(transaction)
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = await repository.get_transactions_for_period(
        account_id=account_id,
        period=period,
    )

    assert result == []

@pytest.mark.asyncio
async def test_get_transactions_for_period_returns_empty_list_when_no_matches(
    db_session,
    period,
):
    repository = AnalyticsRepository(db_session)

    result = await repository.get_transactions_for_period(
        account_id=uuid4(),
        period=period,
    )

    assert result == []

@pytest.mark.asyncio
async def test_get_transactions_for_period_orders_by_created_at(
    db_session,
    period,
):
    account_id = uuid4()

    later = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 20, tzinfo=timezone.utc),
    )
    earlier = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 5, tzinfo=timezone.utc),
    )

    db_session.add_all([later, earlier])
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = await repository.get_transactions_for_period(
        account_id=account_id,
        period=period,
    )

    assert [item.id for item in result] == [
        earlier.id,
        later.id,
    ]

@pytest.mark.asyncio
async def test_iter_transactions_for_period_returns_transactions_in_order(
    db_session,
    period,
):
    account_id = uuid4()

    first = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 5, tzinfo=timezone.utc),
    )

    second = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 15, tzinfo=timezone.utc),
    )

    third = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 20, tzinfo=timezone.utc),
    )

    db_session.add_all([third, first, second])
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = [
        transaction
        async for transaction in repository.iter_transactions_for_period(
            account_id=account_id,
            period=period,
            batch_size=1,
        )
    ]

    assert [item.id for item in result] == [
        first.id,
        second.id,
        third.id,
    ]

@pytest.mark.asyncio
async def test_iter_transactions_for_period_excludes_other_accounts(
    db_session,
    period,
):
    account_id = uuid4()
    another_account_id = uuid4()

    own_transaction = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 10, tzinfo=timezone.utc),
    )

    other_transaction = make_transaction(
        account_id=another_account_id,
        created_at=datetime(2026, 11, 10, tzinfo=timezone.utc),
    )

    db_session.add_all([own_transaction, other_transaction])
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = [
        transaction
        async for transaction in repository.iter_transactions_for_period(
            account_id=account_id,
            period=period,
            batch_size=1,
        )
    ]

    assert len(result) == 1
    assert result[0].id == own_transaction.id


@pytest.mark.asyncio
async def test_iter_transactions_for_period_excludes_end_boundary(
    db_session,
    period,
):
    account_id = uuid4()

    transaction = make_transaction(
        account_id=account_id,
        created_at=period.end_at,
    )

    db_session.add(transaction)
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = [
        item
        async for item in repository.iter_transactions_for_period(
            account_id=account_id,
            period=period,
            batch_size=1,
        )
    ]

    assert result == []


@pytest.mark.asyncio
async def test_iter_transactions_for_period_rejects_invalid_batch_size(
    db_session,
    period,
):
    repository = AnalyticsRepository(db_session)

    for batch_size in (0, -1, True):
        with pytest.raises(ValueError):
            async for _ in repository.iter_transactions_for_period(
                account_id=uuid4(),
                period=period,
                batch_size=batch_size,
            ):
                pass


@pytest.mark.asyncio
async def test_iter_transactions_for_period_returns_empty_stream(
    db_session,
    period,
):
    repository = AnalyticsRepository(db_session)

    result = [
        item 
        async for item in repository.iter_transactions_for_period(
            account_id=uuid4(),
            period=period,
            batch_size=1,
        )
    ]

    assert result == []

@pytest.mark.asyncio
async def test_iter_transactions_for_period_includes_start_boundary(
    db_session,
    period,
):
    account_id = uuid4()

    transaction = make_transaction(
        account_id=account_id,
        created_at=period.start_at,
    )

    db_session.add(transaction)
    await db_session.flush()

    repository = AnalyticsRepository(db_session)

    result = [
        item
        async for item in repository.iter_transactions_for_period(
            account_id=account_id,
            period=period,
            batch_size=1,
        )
    ]

    assert len(result) == 1
    assert result[0].id == transaction.id