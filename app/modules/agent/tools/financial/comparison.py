from typing import Any

from pydantic import BaseModel

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.schemas.tool_contracts import (
    COMPARE_FINANCIAL_PERIODS,
)
from app.modules.agent.schemas.tool_inputs import (
    CompareFinancialPeriodsInput,
)
from app.modules.agent.tools.base import BaseFinancialTool
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)

class FinancialPeriodComparisonTool(BaseFinancialTool):
    """
    Compares determinisitic financial analytics across two periods.
    """

    contract = COMPARE_FINANCIAL_PERIODS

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

        if not isinstance(arguments, CompareFinancialPeriodsInput):
            raise TypeError("Invalid period comparison arguments.")

        result = await self.analytics_service.compare_periods(
            account_id=context.account_id,
            previous_period=arguments.previous_period,
            current_period=arguments.current_period,
        )

        return result.model_dump(mode="json")