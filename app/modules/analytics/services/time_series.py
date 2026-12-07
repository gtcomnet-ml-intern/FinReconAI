from datetime import datetime, time, timedelta
from typing import Iterable
from uuid import UUID

from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.schemas.time_series import (
    TimeSeriesAnalytics,
    TimeSeriesBucket,
)
from app.modules.analytics.services.financial_aggregation import (
    FinancialAggregationService,
    TransactionRecord,
)

class TimeSeriesAnalyticsService:
    def __init__(
        self,
        aggregation_service: FinancialAggregationService | None = None,
    ):
        self.aggregation_service = (
            aggregation_service or FinancialAggregationService()
        )

    def aggregate(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        transactions: Iterable[TransactionRecord],
        granularity: PeriodGranularity | None = None,
    ) -> TimeSeriesAnalytics:
        selected_granularity = granularity or period.granularity

        if selected_granularity is None:
            raise ValueError("A time-series granularity is required")

        transaction_list = list(transactions)

        # Validate ownership, timestamps, transaction data and duplicate IDs
        # across the entire requested period.
        self.aggregation_service.aggregate(
            account_id=account_id,
            period=period,
            transactions=transaction_list,
        )

        intervals = self._build_intervals(
            period=period,
            granularity=selected_granularity,
        )

        transactions_by_bucket: list[list[TransactionRecord]] = [
            [] for _ in intervals
        ]

        for transaction in transaction_list:
            if not period.start_at <= transaction.created_at < period.end_at:
                continue

            local_created_at = transaction.created_at.astimezone(
                period.start_at.tzinfo
            )

            for index, (bucket_start, bucket_end) in enumerate(intervals):
                if bucket_start <= local_created_at < bucket_end:
                    transactions_by_bucket[index].append(transaction)
                    break

        buckets = []

        for (bucket_start, bucket_end), bucket_transactions in zip(
            intervals,
            transactions_by_bucket,
        ):
            bucket_period = AnalyticsPeriod(
                start_at=bucket_start,
                end_at=bucket_end,
                granularity=selected_granularity,
            )

            summary = self.aggregation_service.aggregate(
                account_id=account_id,
                period=bucket_period,
                transactions=bucket_transactions,
            )

            buckets.append(
                TimeSeriesBucket(
                    bucket_start=bucket_start,
                    bucket_end=bucket_end,
                    total_transaction_count=summary.total_transaction_count,
                    currencies=summary.currencies,
                    status_breakdown=summary.status_breakdown,
                )
            )

        return TimeSeriesAnalytics(
            account_id=account_id,
            period_start=period.start_at,
            period_end=period.end_at,
            granularity=selected_granularity,
            buckets=buckets,
        )

    @classmethod
    def _build_intervals(
        cls,
        *,
        period: AnalyticsPeriod,
        granularity: PeriodGranularity,
    ) -> list[tuple[datetime, datetime]]:
        timezone_info = period.start_at.tzinfo
        cursor = period.start_at
        intervals = []

        while cursor < period.end_at:
            calendar_end = cls._next_boundary(
                cursor=cursor,
                granularity=granularity,
                timezone_info=timezone_info,
            )

            bucket_end = min(calendar_end, period.end_at)

            intervals.append((cursor, bucket_end))
            cursor = bucket_end

        return intervals

    @staticmethod
    def _next_boundary(
        *,
        cursor: datetime,
        granularity: PeriodGranularity,
        timezone_info,
    ) -> datetime:
        if granularity == PeriodGranularity.DAILY:
            next_date = cursor.date() + timedelta(days=1)
            return datetime.combine(
                next_date,
                time.min,
                tzinfo=timezone_info,
            )

        if granularity == PeriodGranularity.WEEKLY:
            days_until_monday = 7 - cursor.weekday()
            next_monday = cursor.date() + timedelta(
                days=days_until_monday
            )
            return datetime.combine(
                next_monday,
                time.min,
                tzinfo=timezone_info,
            )

        if granularity == PeriodGranularity.MONTHLY:
            if cursor.month == 12:
                next_year, next_month = cursor.year + 1, 1
            else:
                next_year, next_month = cursor.year, cursor.month + 1

            return datetime(
                next_year,
                next_month,
                1,
                tzinfo=timezone_info,
            )

        if granularity == PeriodGranularity.YEARLY:
            return datetime(
                cursor.year + 1,
                1,
                1,
                tzinfo=timezone_info,
            )

        raise ValueError(
            f"Unsupported granularity: {granularity}"
        )