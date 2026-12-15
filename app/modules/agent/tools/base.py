from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.schemas.tool_contracts import FinancialToolContract

class BaseFinancialTool(ABC):
    """
    Base interface for all registered financial tools.
    """

    contract: FinancialToolContract

    @abstractmethod
    async def execute(
        self,
        *,
        arguments: BaseModel,
        context: AgentExecutionContext,
    ) -> dict[str, Any]:
        """
        Execute a financial operation using validated arguments
        and trusted backend execution context.
        """
        raise NotImplementedError

    