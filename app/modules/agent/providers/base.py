from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.modules.agent.domain.messages import AgentMessage
from app.modules.agent.schemas.tool_contracts import FinancialToolContract

class BaseLLMProvider(ABC):

    @abstractmethod
    async def generate(
        self,
        *,
        messages: Sequence[AgentMessage],
        tools: Sequence[FinancialToolContract],
    ) -> AgentMessage:
        raise NotImplementedError
    