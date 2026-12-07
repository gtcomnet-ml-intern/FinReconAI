import pytest
from datetime import datetime, timezone

from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod

def test_valid_analytics():
    period = AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        granularity=PeriodGranularity.MONTHLY,
    )

    assert period.start_at < period.end_at
    assert period.granularity == PeriodGranularity.MONTHLY

def test_period_rejects_naive_start_datetime():
    with pytest.raises(ValueError, match="start_at must be timezone-aware"):
        AnalyticsPeriod(
            start_at=datetime(2026, 11, 1),
            end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )

def test_period_rejects_naive_end_datetime():
    with pytest.raises(ValueError, match="end_at must be timezone-aware"):
        AnalyticsPeriod(
            start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 1),
        )

def test_period_rejects_start_after_end():
    with pytest.raises(ValueError, match="start_at must be earlier than end_at"):
        AnalyticsPeriod(
            start_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
            end_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        )

def test_period_rejects_equal_start_and_end():
    timestamp = datetime(2026, 11, 1, tzinfo=timezone.utc)

    with pytest.raises(ValueError, match="start_at must be earlier than end_at"):
        AnalyticsPeriod(
            start_at=timestamp,
            end_at=timestamp,
        )