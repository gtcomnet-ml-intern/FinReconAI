
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4, UUID
from datetime import timedelta 

import pytest

from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.services.time_series import (
    TimeSeriesAnalyticsService,
)


@pytest.fixture
def service():
    return TimeSeriesAnalyticsService()


@pytest.fixture
def account_id():
    return uuid4()


def make_transaction(
    account_id,
    created_at,
    amount="1000",
    transaction_type="CREDIT",
    currency="NGN",
    status="SUCCESSFUL",
):
    return SimpleNamespace(
        id=uuid4(),
        account_id=account_id,
        amount=Decimal(amount),
        currency=currency,
        transaction_type=transaction_type,
        status=status,
        created_at=created_at,
    )

async def transaction_stream(transactions):
    for transaction in transactions:
        yield transaction 


def test_daily_time_series_creates_calendar_day_buckets(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 4, tzinfo=timezone.utc),
    )

    transactions = [
        make_transaction(
            account_id,
            datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
            amount="1000",
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 3, 12, tzinfo=timezone.utc),
            amount="2000",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
        granularity=PeriodGranularity.DAILY,
    )

    assert len(result.buckets) == 3
    assert result.buckets[0].total_transaction_count == 1
    assert result.buckets[1].total_transaction_count == 0
    assert result.buckets[2].total_transaction_count == 1


def test_daily_time_series_aggregates_multiple_transactions(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
    )

    transactions = [
        make_transaction(
            account_id,
            datetime(2026, 11, 1, 9, tzinfo=timezone.utc),
            amount="5000",
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 1, 15, tzinfo=timezone.utc),
            amount="2000",
            transaction_type="DEBIT",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
        granularity=PeriodGranularity.DAILY,
    )

    bucket = result.buckets[0]
    currency = bucket.currencies[0]

    assert bucket.total_transaction_count == 2
    assert currency.total_credit_amount == Decimal("5000")
    assert currency.total_debit_amount == Decimal("2000")
    assert currency.net_movement == Decimal("3000")


def test_weekly_time_series_uses_monday_boundaries(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 17, tzinfo=timezone.utc),
    )

    transactions = [
        make_transaction(
            account_id,
            datetime(2026, 11, 3, tzinfo=timezone.utc),
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 10, tzinfo=timezone.utc),
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
        granularity=PeriodGranularity.WEEKLY,
    )

    assert len(result.buckets) == 3

    assert result.buckets[0].bucket_start == period.start_at
    assert result.buckets[0].bucket_end == datetime(
        2026, 11, 9, tzinfo=timezone.utc
    )

    assert result.buckets[1].bucket_start == datetime(
        2026, 11, 9, tzinfo=timezone.utc
    )


def test_monthly_time_series_handles_year_transition(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        end_at=datetime(2027, 3, 1, tzinfo=timezone.utc),
    )

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[],
        granularity=PeriodGranularity.MONTHLY,
    )

    assert len(result.buckets) == 3
    assert result.buckets[0].bucket_start.month == 12
    assert result.buckets[1].bucket_start.year == 2027
    assert result.buckets[1].bucket_start.month == 1
    assert result.buckets[2].bucket_start.month == 2


def test_yearly_time_series_creates_year_buckets(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        end_at=datetime(2028, 1, 1, tzinfo=timezone.utc),
    )

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[],
        granularity=PeriodGranularity.YEARLY,
    )

    assert len(result.buckets) == 3
    assert [bucket.bucket_start.year for bucket in result.buckets] == [
        2025,
        2026,
        2027,
    ]


def test_time_series_keeps_currencies_separate(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
    )

    transactions = [
        make_transaction(
            account_id,
            datetime(2026, 11, 1, 9, tzinfo=timezone.utc),
            amount="5000",
            currency="NGN",
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
            amount="100",
            currency="USD",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
        granularity=PeriodGranularity.DAILY,
    )

    currencies = {
        item.currency: item
        for item in result.buckets[0].currencies
    }

    assert currencies["NGN"].total_credit_amount == Decimal("5000")
    assert currencies["USD"].total_credit_amount == Decimal("100")


def test_time_series_rejects_duplicate_ids_across_buckets(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 3, tzinfo=timezone.utc),
    )

    transaction_id = uuid4()

    first = make_transaction(
        account_id,
        datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
    )
    second = make_transaction(
        account_id,
        datetime(2026, 11, 2, 10, tzinfo=timezone.utc),
    )

    first.id = transaction_id
    second.id = transaction_id

    with pytest.raises(ValueError, match="Duplicate transaction ID"):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[first, second],
            granularity=PeriodGranularity.DAILY,
        )


def test_time_series_requires_granularity(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
    )

    with pytest.raises(
        ValueError,
        match="granularity is required",
    ):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[],
        )


def test_time_series_rejects_wrong_account(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
    )

    transaction = make_transaction(
        uuid4(),
        datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
    )

    with pytest.raises(
        ValueError,
        match="does not belong to the requested account",
    ):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[transaction],
            granularity=PeriodGranularity.DAILY,
        )

def test_daily_series_clips_partial_period_boundaries(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(
            2026, 11, 1, 10, tzinfo=timezone.utc 
        ),
        end_at=datetime(
            2026, 11, 3, 15, tzinfo=timezone.utc 
        ),
    )

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[],
        granularity=PeriodGranularity.DAILY,
    )

    assert len(result.buckets) == 3

    assert result.buckets[-1].bucket_start == datetime(
        2026, 11, 3, 0, tzinfo=timezone.utc 
    )
    assert result.buckets[-1].bucket_end == period.end_at 

def test_assigns_transactions_using_period_timezone(
    service,
    account_id,
):
    local_timezone = timezone(timedelta(hours=1))

    period = AnalyticsPeriod(
        start_at=datetime(
            2026, 11, 1, 0, tzinfo=local_timezone
        ),
        end_at=datetime(
            2026, 11, 2, 0, tzinfo=local_timezone
        ),
    )

    transaction = make_transaction(
        account_id,
        datetime(
            2026, 11, 1, 22, 30, tzinfo=timezone.utc 
        ),
    )

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[transaction],
        granularity=PeriodGranularity.DAILY,
    )

    assert len(result.buckets) == 1
    assert result.buckets[0].total_transaction_count == 1

@pytest.mark.asyncio
async def test_aggregate_stream_matches_regular_aggregation(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 4, tzinfo=timezone.utc),
    )

    transactions = [
        make_transaction(
            account_id,
            datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
            amount="5000",
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 2, 12, tzinfo=timezone.utc),
            amount="2000",
            transaction_type="DEBIT",
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 3, 14, tzinfo=timezone.utc),
            amount="100",
            currency="USD",
        ),
    ]

    expected = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
        granularity=PeriodGranularity.DAILY,
    )

    actual = await service.aggregate_stream(
        account_id=account_id,
        period=period,
        transactions=transaction_stream(transactions),
        granularity=PeriodGranularity.DAILY,
    )

    assert actual == expected


@pytest.mark.asyncio
async def test_aggregate_stream_preserves_empty_buckets(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 4, tzinfo=timezone.utc),
    )

    result = await service.aggregate_stream(
        account_id=account_id,
        period=period,
        transactions=transaction_stream([]),
        granularity=PeriodGranularity.DAILY,
    )

    assert len(result.buckets) == 3

    assert all(
        bucket.total_transaction_count == 0
        for bucket in result.buckets 
    )

@pytest.mark.asyncio
async def test_aggregate_stream_excludes_transactions_outside_period(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 3, tzinfo=timezone.utc),
    )

    transactions = [
        make_transaction(
            account_id,
            datetime(2026, 10, 31, 23, tzinfo=timezone.utc),
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
        ),
        make_transaction(
            account_id,
            datetime(2026, 11, 3, 0, tzinfo=timezone.utc),
        ),
    ]

    result = await service.aggregate_stream(
        account_id=account_id,
        period=period,
        transactions=transaction_stream(transactions),
        granularity=PeriodGranularity.DAILY,
    )

    assert sum(
        bucket.total_transaction_count
        for bucket in result.buckets 
    ) == 1

@pytest.mark.asyncio
async def test_aggregate_stream_rejects_wrong_account(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 2, tzinfo=timezone.utc),
    )

    transaction = make_transaction(
        uuid4(),
        datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
    )

    with pytest.raises(
        ValueError,
        match="does not belong to the requested account",
    ):
        await service.aggregate_stream(
            account_id=account_id,
            period=period,
            transactions=transaction_stream([transaction]),
            granularity=PeriodGranularity.DAILY,
        )

@pytest.mark.asyncio
async def test_aggregate_stream_rejects_duplicate_ids_across_buckets(
    service,
    account_id,
):
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 11, 3, tzinfo=timezone.utc),
    )

    transaction_id = uuid4()

    first = make_transaction(
        account_id,
        datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
    )
    second = make_transaction(
        account_id,
        datetime(2026, 11, 2, 10, tzinfo=timezone.utc),
    )

    first.id = transaction_id
    second.id = transaction_id

    with pytest.raises(ValueError, match="Duplicate transaction ID"):
        await service.aggregate_stream(
            account_id=account_id,
            period=period,
            transactions=transaction_stream([first, second]),
            granularity=PeriodGranularity.DAILY, 
        )
