from typing import Any

from pydantic import BaseModel

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.schemas.tool_contracts import (
    GET_FINANCIAL_SUMMARY,
)
from app.modules.agent.schemas.tool_inputs import (
    GetFinancialSummaryInput,
)
from app.modules.agent.tools.base import BaseFinancialTool
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)

class FinancialSummaryTool(BaseFinancialTool):
    """
    Retrieves deterministic financial summary data.
    """

    contract = GET_FINANCIAL_SUMMARY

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

        if not isinstance(arguments, GetFinancialSummaryInput):
            raise TypeError("Invalid financial summary arguments.")


        result = await self.analytics_service.get_summary(
            account_id=context.account_id,
            period=arguments.period,
        )

        return result.model_dump(mode="json")