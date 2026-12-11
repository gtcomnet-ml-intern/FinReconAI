from uuid import UUID

from app.modules.analytics.repositories.analytics_repository import (
    AnalyticsRepository,
)
from app.modules.analytics.schemas.analytics import FinancialSummary
from app.modules.analytics.schemas.comparison import FinancialPeriodComparison
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.schemas.time_series import TimeSeriesAnalytics
from app.modules.analytics.services.financial_aggregation import (
    FinancialAggregationService,
)
from app.modules.analytics.services.period_comparison import (
    FinancialPeriodComparisonService,
)
from app.modules.analytics.services.time_series import TimeSeriesAnalyticsService



class FinancialAnalyticsService:
    def __init__(
        self,
        repository: AnalyticsRepository,
        aggregation_service: FinancialAggregationService,
        time_series_service: TimeSeriesAnalyticsService,
        comparison_service: FinancialPeriodComparisonService,
    ) -> None:
        self.repository = repository
        self.aggregation_service = aggregation_service
        self.time_series_service = time_series_service
        self.comparison_service = comparison_service

    async def get_summary(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
    ) -> FinancialSummary:
        """
        Calculates a financial summary using streams trasnsactions.

        Transactions are processed incrementally without loading the
        complete result set into application memory.
        """

        accumulator = self.aggregation_service.create_accumulator(
            account_id=account_id,
            period=period,
        )

        async for transaction in self.repository.iter_transactions_for_period(
            account_id=account_id,
            period=period,
        ):
            accumulator.add(transaction)

        return accumulator.build()

    async def get_time_series(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
    ) -> TimeSeriesAnalytics:

        accumulator = self.time_series_service.create_accumulator(
            account_id=account_id,
            period=period,
        )

        async for transaction in self.repository.iter_transactions_for_period(
            account_id=account_id,
            period=period,
        ):
            accumulator.add(transaction)

        return accumulator.build()

    
    async def compare_periods(
        self,
        *,
        account_id: UUID,
        previous_period: AnalyticsPeriod,
        current_period: AnalyticsPeriod,
    ) -> FinancialPeriodComparison:
        previous_transactions = (
            await self.repository.get_transactions_for_period(
                account_id=account_id,
                period=previous_period,
            )
        )

        current_transactions = (
            await self.repository.get_transactions_for_period(
                account_id=account_id,
                period=current_period,
            )
        )

        previous_summary = self.aggregation_service.aggregate(
            account_id=account_id,
            period=previous_period,
            transactions=previous_transactions,
        )

        current_summary = self.aggregation_service.aggregate(
            account_id=account_id,
            period=current_period,
            transactions=current_transactions,
        )

        return self.comparison_service.compare(
            previous=previous_summary,
            current=current_summary,
        )