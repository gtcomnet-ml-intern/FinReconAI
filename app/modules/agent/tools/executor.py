from typing import Any

from pydantic import BaseModel, ValidationError

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.domain.tool_call import (
    AgentToolCall,
    AgentToolResult,
)
from app.modules.agent.tools.registry import (
    FinancialToolRegistry,
    ToolNotFoundError,
)

class FinancialToolExecutor:
    """
    Validates and executes approved financial tools.
    """

    def __init__(self, registry: FinancialToolRegistry) -> None:
        self.registry = registry

    async def execute(
        self,
        *,
        tool_call: AgentToolCall,
        context: AgentExecutionContext,
    ) -> AgentToolResult:

        try:
            tool = self.registry.get(tool_call.tool_name)
        except ToolNotFoundError:
            return AgentToolResult(
                call_id=tool_call.call_id,
                tool_name=tool_call.tool_name,
                success=False,
                error="TOOL_NOT_FOUND",
            )

        # Account identity must never be controlled by the LLM.
        if "account_id" in tool_call.arguments:
            return AgentToolResult(
                call_id=tool_call.call_id,
                tool_name=tool_call.tool_name,
                success=False,
                error="ACCOUNT_CONTEXT_NOT_ALLOWED",
            )

        try:
            validated_arguments: BaseModel = (
                tool.contract.input_schema.model_validate(
                    tool_call.arguments
                )
            )

        except ValidationError:
            return AgentToolResult(
                call_id=tool_call.call_id,
                tool_name=tool_call.tool_name,
                success=False,
                error="INVALID_TOOL_ARGUMENTS",
            )

        try:
            data: dict[str, Any] = await tool.execute(
                arguments=validated_arguments,
                context=context,
            )

            if not isinstance(data, dict):
                raise TypeError(
                    "Financial tools must be return dictionaries."
                )

            return AgentToolResult(
                call_id=tool_call.call_id,
                tool_name=tool_call.tool_name,
                success=True,
                data=data,
            )

        except Exception:
            # Do not expose internal exception details to the LLM.
            # Detailed logging will be added during prouction hardening.
            return AgentToolResult(
                call_id=tool_call.call_id,
                tool_name=tool_call.tool_name,
                success=False,
                error="TOOL_EXECUTION_FAILED"
            )