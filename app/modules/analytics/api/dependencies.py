from uuid import UUID

from fastapi import HTTPException, status, Depends 
from sqlalchemy.ext.asyncio import AsyncSession


from app.db.session import get_db_session
from app.modules.analytics.repositories.analytics_repository import (
    AnalyticsRepository,
)
from app.modules.analytics.services.financial_aggregation import (
    FinancialAggregationService,
)
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)
from app.modules.analytics.services.period_comparison import (
    FinancialPeriodComparisonService,
)
from app.modules.analytics.services.time_series import (
    TimeSeriesAnalyticsService,
)


async def get_current_account_id() -> UUID:
    """
    Temporary authentication boundary.

    Replace this implementation when the fintech application's
    authentication integration is available.
    """

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Account authentication has not been configured",
    )

def get_financial_analytics_service(
    session: AsyncSession = Depends(get_db_session),
) -> FinancialAnalyticsService:
    repository = AnalyticsRepository(session)
    aggregation_service = FinancialAggregationService()


    return FinancialAnalyticsService(
        repository=repository,
        aggregation_service=aggregation_service,
        time_series_service=TimeSeriesAnalyticsService(
            aggregation_service=aggregation_service,
        ),
        comparison_service=FinancialPeriodComparisonService(),
    )