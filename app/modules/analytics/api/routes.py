from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError

from app.modules.analytics.api.dependencies import (
    get_current_account_id,
    get_financial_analytics_service,
)
from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.analytics import FinancialSummary
from app.modules.analytics.schemas.comparison import FinancialPeriodComparison
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.schemas.time_series import TimeSeriesAnalytics
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)

router = APIRouter()

def build_period(
    start_at: datetime,
    end_at: datetime,
    granularity: PeriodGranularity | None = None,
) -> AnalyticsPeriod:
    try:
        return AnalyticsPeriod(
            start_at=start_at,
            end_at=end_at,
            granularity=granularity,
        )
    except (ValueError, ValidationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

@router.get(
    "/summary",
    response_model=FinancialSummary,
    status_code=status.HTTP_200_OK,
)
async def get_financial_summary(
    start_at: datetime = Query(...),
    end_at: datetime = Query(...),
    account_id: UUID = Depends(get_current_account_id),
    service: FinancialAnalyticsService = Depends(
        get_financial_analytics_service
    ),
):
    period = build_period(start_at, end_at)

    return await service.get_summary(
        account_id=account_id,
        period=period,
    )

@router.get(
    "/time-series",
    response_model=TimeSeriesAnalytics,
    status_code=status.HTTP_200_OK,
)
async def get_financial_time_series(
    start_at: datetime = Query(...),
    end_at: datetime = Query(...),
    granularity: PeriodGranularity = Query(...),
    account_id: UUID = Depends(get_current_account_id),
    service: FinancialAnalyticsService = Depends(
        get_financial_analytics_service
    ),
):
    period = build_period(
        start_at,
        end_at,
        granularity,
    )

    return await service.get_time_series(
        account_id=account_id,
        period=period,
    )

@router.get(
    "/compare",
    response_model=FinancialPeriodComparison,
    status_code=status.HTTP_200_OK,
)
async def compare_financial_periods(
    previous_start_at: datetime = Query(...),
    previous_end_at: datetime = Query(...),
    current_start_at: datetime = Query(...),
    current_end_at: datetime = Query(...),
    account_id: UUID = Depends(get_current_account_id),
    service: FinancialAnalyticsService = Depends(
        get_financial_analytics_service
    ),
):
    previous_period = build_period(
        previous_start_at,
        previous_end_at,
    )

    current_period = build_period(
        current_start_at,
        current_end_at,
    )

    return await service.compare_periods(
        account_id=account_id,
        previous_period=previous_period,
        current_period=current_period,
    )