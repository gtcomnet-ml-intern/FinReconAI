from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.agent.schemas.tool_inputs import (
    GetFinancialSummaryInput,
    GetFinancialTimeSeriesInput,
    CompareFinancialPeriodsInput,
    GetReconciliationInput,
)
from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod

@pytest.fixture
def valid_period():
    return AnalyticsPeriod(
        start_at=datetime(
            2026, 1, 1, 0, 0,
            tzinfo=timezone.utc,
        ),
        end_at=datetime(
            2026, 2, 1, 0, 0,
            tzinfo=timezone.utc,
        ),
        granularity=PeriodGranularity.MONTHLY,
    )

def test_financial_summary_input_accepts_valid_period(valid_period):
    result = GetFinancialSummaryInput(period=valid_period)

    assert result.period == valid_period

def test_financial_summary_input_rejects_account_id(valid_period):
    with pytest.raises(ValidationError):
        GetFinancialSummaryInput(
            period=valid_period,
            account_id=uuid4(),
        )

def test_time_series_input_accepts_valid_arguments(valid_period):
    result = GetFinancialTimeSeriesInput(
        period=valid_period,
    )
    assert result.period.granularity == PeriodGranularity.MONTHLY

def test_time_series_input_rejects_missing_granularity():
    period = AnalyticsPeriod(
        start_at=datetime(
            2026, 1, 1, 0, 0,
            tzinfo=timezone.utc,
        ),
        end_at=datetime(
            2026, 2, 1, 0, 0,
            tzinfo=timezone.utc,
        ),
        granularity=None,
    )

    with pytest.raises(
        ValidationError,
        match="A granularity is required",
    ):
        GetFinancialTimeSeriesInput(period=period)

def test_time_series_input_rejects_invalid_granularity(valid_period):
    with pytest.raises(ValidationError):
        GetFinancialTimeSeriesInput(
            period=valid_period,
            granularity="HOURLY",
        )

def test_compare_periods_accepts_valid_periods(valid_period):
    current_period = AnalyticsPeriod(
        start_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )

    result = CompareFinancialPeriodsInput(
        previous_period=valid_period,
        current_period=current_period,
    )

    assert result.previous_period == valid_period
    assert result.current_period == current_period


def test_compare_periods_does_not_require_adjacent_periods(valid_period):
    current_period = AnalyticsPeriod(
        start_at=datetime(2026, 4, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )

    result = CompareFinancialPeriodsInput(
        previous_period=valid_period,
        current_period=current_period,
    )

    assert result.current_period == current_period


def test_reconciliation_input_accepts_valid_uuid():
    reconciliation_id = uuid4()

    result = GetReconciliationInput(
        reconciliation_id=reconciliation_id
    )

    assert result.reconciliation_id == reconciliation_id

def test_reconciliation_input_rejects_invalid_uuid():
    with pytest.raises(ValidationError):
        GetReconciliationInput(
            reconciliation_id="not-a-uuid"
        )

def test_input_schemas_are_immutable(valid_period):
    result = GetFinancialSummaryInput(period=valid_period)

    with pytest.raises(ValidationError):
        result.period = valid_period