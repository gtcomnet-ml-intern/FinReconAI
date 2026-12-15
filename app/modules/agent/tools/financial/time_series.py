from typing import Any

from pydantic import BaseModel

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.schemas.tool_contracts import (
    GET_FINANCIAL_TIME_SERIES,
)
from app.modules.agent.schemas.tool_inputs import (
    GetFinancialTimeSeriesInput,
)
from app.modules.agent.tools.base import BaseFinancialTool
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)

class FinancialTimeSeriesTool(BaseFinancialTool):
    """
    Retrieves deterministic financial time-series data.
    """

    contract = GET_FINANCIAL_TIME_SERIES

    def __init__(
        self,
        analytics_service: FinancialAnalyticsService,
    ) -> None:
        self.analytics_service = analytics_service

    async def execute(
        self,
        *,
        arguments: BaseModel,
        context: AgentExecutionContext,
    ) -> dict[str, Any]:

        if not isinstance(arguments, GetFinancialTimeSeriesInput):
            raise TypeError("Invalid time-series arguments.")

        result = await self.analytics_service.get_time_series(
            account_id=context.account_id,
            period=arguments.period,
        )

        return result.model_dump(mode="json")