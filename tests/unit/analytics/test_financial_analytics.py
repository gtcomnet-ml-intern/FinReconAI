from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4
from unittest.mock import AsyncMock, Mock, call

import pytest

from app.modules.analytics.schemas.analytics import FinancialSummary
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)



@pytest.fixture
def account_id():
    return uuid4()

@pytest.fixture
def period():
    return AnalyticsPeriod(
        start_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
    )

@pytest.fixture
def analytics_dependencies():
    repository = Mock()
    repository.get_transactions_for_period = AsyncMock(return_value=[])
    repository.iter_transactions_for_period = Mock(
        return_value=stream_transactions([])
    )

    aggregation_service = Mock()
    time_series_service = Mock()
    comparison_service = Mock()

    accumulator = Mock()
    accumulator.build.return_value = Mock(spec=FinancialSummary)

    aggregation_service.create_accumulator.return_value = accumulator 

    service = FinancialAnalyticsService(
        repository=repository,
        aggregation_service=aggregation_service,
        time_series_service=time_series_service,
        comparison_service=comparison_service,
    )

    return (
        service,
        repository,
        aggregation_service,
        time_series_service,
        comparison_service,
    )

async def stream_transactions(transactions):
    for transaction in transactions:
        yield transaction 

@pytest.mark.asyncio
async def test_get_summary_effective_transactions_and_aggregates(
    account_id,
    period,
    analytics_dependencies,
):
    service, repository, aggregation, _, _ = analytics_dependencies

    expected_summary = Mock(spec=FinancialSummary)

    accumulator = aggregation.create_accumulator.return_value
    accumulator.build.return_value = expected_summary 

    result = await service.get_summary(
        account_id=account_id,
        period=period,
    )

    repository.iter_transactions_for_period.assert_called_once_with(
        account_id=account_id,
        period=period,
    )

    aggregation.create_accumulator.assert_called_once_with(
        account_id=account_id,
        period=period,
    )

    accumulator.build.assert_called_once()

    assert result is expected_summary

@pytest.mark.asyncio
async def test_get_time_series_delegates_to_time_series_engine(
    account_id,
    period,
    analytics_dependencies,
):
    service, repository, _, time_series, _ = analytics_dependencies

    expected_result = Mock()

    accumulator = time_series.create_accumulator.return_value
    accumulator.build.return_value = expected_result 

    result = await service.get_time_series(
        account_id=account_id,
        period=period,
    )

    repository.iter_transactions_for_period.assert_called_once_with(
        account_id=account_id,
        period=period,
    )
    repository.get_transactions_for_period.assert_not_awaited()
    
    time_series.create_accumulator.assert_called_once_with(
        account_id=account_id,
        period=period,
    )

    accumulator.build.assert_called_once()

    assert result is expected_result

@pytest.mark.asyncio
async def test_get_time_series_adds_streamed_transactions(
    account_id,
    period,
    analytics_dependencies,
):
    service, repository, _, time_series, _ = analytics_dependencies

    transactions = [
        Mock(),
        Mock(),
        Mock(),
    ]

    repository.iter_transactions_for_period = Mock(
        return_value=stream_transactions(transactions)
    )

    accumulator = time_series.create_accumulator.return_value

    await service.get_time_series(
        account_id=account_id,
        period=period,
    )

    assert accumulator.add.call_count == len(transactions)

    accumulator.add.assert_has_calls(
        [call(transaction) for transaction in transactions]
    )

@pytest.mark.asyncio
async def test_compare_periods_aggregate_both_periods(
    account_id,
    analytics_dependencies,
):
    service, repository, aggregation, _, comparison = analytics_dependencies

    previous_period = AnalyticsPeriod(
        start_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 2, 1,tzinfo=timezone.utc),
    )
    current_period = AnalyticsPeriod(
        start_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )

    previous_summary = Mock()
    current_summary = Mock()
    expected_comparison = Mock()

    aggregation.aggregate.side_effect = [
        previous_summary,
        current_summary,
    ]
    comparison.compare.return_value = expected_comparison

    result = await service.compare_periods(
        account_id=account_id,
        previous_period=previous_period,
        current_period=current_period,
    )

    assert repository.get_transactions_for_period.await_count == 2
    assert aggregation.aggregate.call_count == 2

    comparison.compare.assert_called_once_with(
        previous=previous_summary,
        current=current_summary,
    )
    assert result is expected_comparison

@pytest.mark.asyncio
async def test_get_summary_streams_transactions_and_builds_summary(
    account_id,
    period,
    analytics_dependencies,
):
    service, repository, aggregation, _, _ = analytics_dependencies

    accumulator = aggregation.create_accumulator.return_value
    expected_summary = accumulator.build.return_value

    result = await service.get_summary(
        account_id=account_id,
        period=period,
    )

    repository.iter_transactions_for_period.assert_called_once_with(
        account_id=account_id,
        period=period,
    )

    aggregation.create_accumulator.assert_called_once_with(
        account_id=account_id,
        period=period,
    )

    accumulator.build.assert_called_once_with()

    assert result is expected_summary


@pytest.mark.asyncio
async def test_get_summary_adds_each_streamed_transaction(
    account_id,
    period,
    analytics_dependencies,
):
    service, repository, aggregation, _, _ = analytics_dependencies

    transactions = [
        Mock(),
        Mock(),
        Mock(),
    ]

    repository.iter_transactions_for_period = Mock(
        return_value=stream_transactions(transactions)
    )

    accumulator = aggregation.create_accumulator.return_value

    await service.get_summary(
        account_id=account_id,
        period=period,
    )

    assert accumulator.add.call_count == 3

    accumulator.add.assert_has_calls(
        [call(transaction) for transaction in transactions]
    )