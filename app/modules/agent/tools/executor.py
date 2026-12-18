from typing import Any
import json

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

    Security responsibilities:
    - Only registered tools may execute.
    - Account identity cannot be supplied by the LLM.
    - Tool arguments must satisfy their Pydantic schemas.
    - Tool outputs must be JSON-serializable.
    - Tool output size is bounded.
    - Internal exceptions are never exposed to the LLM.
    """

    _FORBIDDEN_ARGUMENT_KEYS = {
        "account_id",
        "tenant_id",
        "user_id",
    }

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
            return self._failure(
                tool_call,
                "TOOL_NOT_FOUND",
            )

        # Account identity must never be controlled by the LLM.
        if self._contains_forbidden_identity_key(
            tool_call.arguments
        ):
            return self._failure(
                tool_call,
                "ACCOUNT_CONTEXT_NOT_ALLOWED",
            )

        try:
            validated_arguments: BaseModel = (
                tool.contract.input_schema.model_validate(
                    tool_call.arguments
                )
            )

        except ValidationError:
            return self._failure(
                tool_call,
                "INVALID_TOOL_ARGUMENTS",
            )

        try:
            data: Any = await tool.execute(
                arguments=validated_arguments,
                context=context,
            )

            if not isinstance(data, dict):
                return self._failure(
                    tool_call,
                    "INVALID_TOOL_OUTPUT",
                )

            # Strict JSON serialization prevents unexpected objects,
            # NaN, Infinity, and circular references from passing.

            serialized_data = json.dumps(
                data,
                ensure_ascii=False,
                allow_nan=False,
            )

            if (
                len(serialized_data)
                > context.policy.max_tool_output_chars
            ):
                return self._failure(
                    tool_call,
                    "TOOL_OUTPUT_LIMIT_EXCEEDED",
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
            return self._failure(
                tool_call,
                "TOOL_EXECUTION_FAILED",
            )

    @classmethod
    def _contains_forbidden_identity_key(
        cls,
        value: Any,
    ) -> bool:
        """
        Recursively inspect argument dictionaries and lists.

        This prevents identity fields from being hidden inside
        nested argument structures.
        """

        if isinstance(value, dict):
            for key, nested_value in value.items():
                if (
                    isinstance(key, str)
                    and key.casefold()
                    in cls._FORBIDDEN_ARGUMENT_KEYS
                ):
                    return True

                if cls._contains_forbidden_identity_key(
                    nested_value
                ):
                    return True

        elif isinstance(value, (list, tuple)):
            return any(
                cls._contains_forbidden_identity_key(item)
                for item in value 
            )

        return False

    @staticmethod
    def _failure(
        tool_call: AgentToolCall,
        error: str,
    ) -> AgentToolResult:
        return AgentToolResult(
            call_id=tool_call.call_id,
            tool_name=tool_call.tool_name,
            success=False,
            error=error,
        )