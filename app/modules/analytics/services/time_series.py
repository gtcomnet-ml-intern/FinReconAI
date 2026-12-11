from datetime import datetime, time, timedelta, timezone
from typing import AsyncIterable, Iterable
from uuid import UUID

from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.schemas.time_series import (
    TimeSeriesAnalytics,
    TimeSeriesBucket,
)
from app.modules.analytics.services.financial_aggregation import (
    FinancialAggregationAccumulator,
    FinancialAggregationService,
    TransactionRecord,
)


class TimeSeriesAggregationAccumulator:
    """
    Incrementally aggregates transactions into calendar-based buckets.

    A single validation accumulator checks account ownership, transaction
    validity and duplicate IDs across the entire input stream.
    """

    def __init__(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        granularity: PeriodGranularity,
        aggregation_service: FinancialAggregationService,
    ):
        self.account_id = account_id
        self.period = period
        self.granularity = granularity
        self.aggregation_service = aggregation_service

        self.intervals = TimeSeriesAnalyticsService._build_intervals(
            period=period,
            granularity=granularity,
        )

        # Validate every transaction and track duplicate IDs globally.
        self.validation_accumulator = (
            aggregation_service.create_accumulator(
                account_id=account_id,
                period=period,
            )
        )

        # Bucket accumulators only maintain their financial totals.
        self.bucket_accumulators = [
            FinancialAggregationAccumulator(
                account_id=account_id,
                period=AnalyticsPeriod(
                    start_at=bucket_start,
                    end_at=bucket_end,
                    granularity=granularity,
                ),
                track_duplicate_ids=False,
            )
            for bucket_start, bucket_end in self.intervals
        ]

        self.bucket_starts = [
            bucket_start for bucket_start, _ in self.intervals 
        ]

    def add(self, transaction: TransactionRecord) -> None:
        # Always validate, even if the transaction is outside the period.
        self.validation_accumulator.add(transaction)

        if not (
            self.period.start_at
            <= transaction.created_at
            < self.period.end_at 
        ): 
            return

        local_created_at = transaction.created_at.astimezone(
            self.period.start_at.tzinfo
        )

        # Find the most recent bucket start not later than this transaction.
        from bisect import bisect_right

        bucket_index = bisect_right(
            self.bucket_starts,
            local_created_at, 
        ) - 1

        if bucket_index < 0:
            return

        bucket_start, bucket_end = self.intervals[bucket_index]

        if bucket_start <= local_created_at < bucket_end:
            self.bucket_accumulators[bucket_index].add(transaction)

    def build(self) -> TimeSeriesAnalytics:
        buckets = []

        for (
            bucket_start,
            bucket_end,
        ), accumulator in zip(
            self.intervals,
            self.bucket_accumulators, 
        ):
            summary = accumulator.build()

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
            account_id=self.account_id,
            period_start=self.period.start_at,
            period_end=self.period.end_at,
            granularity=self.granularity,
            buckets=buckets,
        )



class TimeSeriesAnalyticsService:
    def __init__(
        self,
        aggregation_service: FinancialAggregationService | None = None,
    ):
        self.aggregation_service = (
            aggregation_service or FinancialAggregationService()
        )

    def create_accumulator(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        granularity: PeriodGranularity | None = None,
    ) -> TimeSeriesAggregationAccumulator:
        selected_granularity = granularity or period.granularity

        if selected_granularity is None:
            raise ValueError("A time series granularity is required")

        return TimeSeriesAggregationAccumulator(
            account_id=account_id,
            period=period,
            granularity=selected_granularity,
            aggregation_service=self.aggregation_service, 
        )

    def aggregate(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        transactions: Iterable[TransactionRecord],
        granularity: PeriodGranularity | None = None,
    ) -> TimeSeriesAnalytics:
        """Preserves the existing synchronous interface."""
        accumulator = self.create_accumulator(
            account_id=account_id,
            period=period,
            granularity=granularity,
        )

        for transaction in transactions:
            accumulator.add(transaction)

        return accumulator.build()

    async def aggregate_stream(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        transactions: AsyncIterable[TransactionRecord],
        granularity: PeriodGranularity | None = None,
    ) -> TimeSeriesAnalytics:
        """Aggregates an asynchronous transaction stream."""
        accumulator = self.create_accumulator(
            account_id=account_id,
            period=period,
            granularity=granularity,
        )

        async for transaction in transactions:
            accumulator.add(transaction)

        return accumulator.build()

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