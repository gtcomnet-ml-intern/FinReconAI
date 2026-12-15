from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock
from uuid import uuid4


import pytest

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.schemas.tool_inputs import (
    GetFinancialSummaryInput,
    GetFinancialTimeSeriesInput,
    CompareFinancialPeriodsInput
)
from app.modules.agent.tools.financial.summary import (
    FinancialSummaryTool,
)
from app.modules.agent.tools.financial.time_series import (
    FinancialTimeSeriesTool,
)
from app.modules.agent.tools.financial.comparison import (
    FinancialPeriodComparisonTool,
)
from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod

@pytest.fixture
def account_id():
    return uuid4()


@pytest.fixture
def context(account_id):
    return AgentExecutionContext(account_id=account_id)

@pytest.fixture
def period():
    return AnalyticsPeriod(
        start_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
    )

@pytest.fixture
def analytics_service():
    return Mock(
        get_summary=AsyncMock(),
        get_time_series=AsyncMock(),
        compare_periods=AsyncMock(),
    )

@pytest.mark.asyncio
async def test_summary_tool_calls_analytics_service(
    analytics_service,
    context,
    period,
):
    expected = Mock()
    expected.model_dump.return_value = {"total_transaction_count": 10}
    analytics_service.get_summary.return_value = expected

    tool = FinancialSummaryTool(analytics_service)

    result = await tool.execute(
        arguments=GetFinancialSummaryInput(period=period),
        context=context,
    )

    analytics_service.get_summary.assert_awaited_once_with(
        account_id=context.account_id,
        period=period,
    )
    assert result == {"total_transaction_count": 10}

@pytest.mark.asyncio
async def test_time_series_tool_calls_analytics_service(
    analytics_service,
    context,
):
    period=AnalyticsPeriod(
        start_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        granularity=PeriodGranularity.DAILY,
    )

    expected = Mock()
    expected.model_dump.return_value = {"buckets": []}
    analytics_service.get_time_series.return_value = expected

    tool = FinancialTimeSeriesTool(analytics_service)

    result = await tool.execute(
        arguments=GetFinancialTimeSeriesInput(period=period),
        context=context,
    )

    analytics_service.get_time_series.assert_awaited_once_with(
        account_id=context.account_id,
        period=period,
    )
    assert result == {"buckets": []}

@pytest.mark.asyncio
async def test_comparison_tool_calls_analytics_service(
    analytics_service,
    context,
    period,
):
    current_period = AnalyticsPeriod(
        start_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )

    expected = Mock()
    expected.model_dump.return_value = {"comparisons": []}
    analytics_service.compare_periods.return_value = expected

    tool = FinancialPeriodComparisonTool(analytics_service)

    result = await tool.execute(
        arguments=CompareFinancialPeriodsInput(
            previous_period=period,
            current_period=current_period,
        ),
        context=context,
    )

    analytics_service.compare_periods.assert_awaited_once_with(
        account_id=context.account_id,
        previous_period=period,
        current_period=current_period,
    )
    assert result == {"comparisons": []}


@pytest.mark.asyncio
async def test_summary_tool_rejects_wrong_statement_schema(
    analytics_service,
    context,
):
    tool = FinancialSummaryTool(analytics_service)

    with pytest.raises(TypeError):
        await tool.execute(
            arguments=GetFinancialTimeSeriesInput(
                period=AnalyticsPeriod(
                    start_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                    end_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
                    granularity=PeriodGranularity.DAILY,
                )
            ),
            context=context,
        )

    analytics_service.get_summary.assert_not_awaited()