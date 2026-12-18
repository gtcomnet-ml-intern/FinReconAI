import asyncio
import json

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.domain.messages import AgentMessage
from app.modules.agent.domain.tool_call import AgentToolCall
from app.modules.agent.providers.base import BaseLLMProvider
from app.modules.agent.schemas.agent_request import AgentRequest
from app.modules.agent.schemas.agent_response import AgentResponse
from app.modules.agent.services.message_builder import AgentMessageBuilder
from app.modules.agent.tools.executor import FinancialToolExecutor
from app.modules.agent.tools.registry import FinancialToolRegistry
from app.modules.agent.services.tool_result_serializer import (
    serialize_tool_result,
)
from app.modules.agent.services.response_sanitizer import (
    AgentResponseSanitizer,
)
from app.modules.agent.services.evidence_tracker import (
    FinancialEvidenceTracker,
)
from app.modules.agent.services.response_grounding import (
    AgentResponseGroundingValidator,
)


class AgentOrchestrationError(Exception):
    """Raised when the agent orchestration process fails."""

class AgentExecutionTimeout(Exception):
    """Raised when the agent exceeds its execution deadline."""

class AgentProviderError(Exception):
    """Raised when the LLM provider fails."""

class AgentOrchestrator:
    """
    Coordinates the FinRecon AI agent execution lifecycle.

    Responsibilities:
    - Build the initial conversation.
    - Communicate with the LLM provider.
    - Execute approved financial tools.
    - Manage tool-call and iteration limits.
    - Enforce an overall execution timeout.
    - Return the final agent response.
    """

    def __init__(
        self,
        *,
        provider: BaseLLMProvider,
        registry: FinancialToolRegistry,
        tool_executor: FinancialToolExecutor,
        message_builder: AgentMessageBuilder,
        response_sanitizer: AgentResponseSanitizer | None = None,
        response_grounding_validator: (
            AgentResponseGroundingValidator | None 
        ) = None,
    ) -> None:
        self.provider = provider
        self.registry = registry
        self.tool_executor = tool_executor
        self.message_builder = message_builder
        self.response_sanitizer = (
            response_sanitizer or AgentResponseSanitizer()
        )
        self.response_grounding_validator = (
            response_grounding_validator
            or AgentResponseGroundingValidator()
        )

    async def run(
        self,
        *,
        request: AgentRequest,
        context: AgentExecutionContext,
    ) -> AgentResponse:
        """
        Execute an agent request within the configured deadline.
        """

        try:
            async with asyncio.timeout(
                context.policy.timeout_seconds
            ):
                return await self._run(
                    request=request,
                    context=context,
                )

        except TimeoutError as exc:
            raise AgentExecutionTimeout(
                "The agent request exceeded its execution deadline."
            ) from exc 

    async def _run(
        self,
        *,
        request: AgentRequest,
        context: AgentExecutionContext,
    ) -> AgentResponse:

        messages = self.message_builder.build_initial_messages(
            request=request,
            context=context,
        )

        tool_contracts = [
            tool.contract
            for tool in self.registry.list_tools()
        ]

        evidence_tracker = FinancialEvidenceTracker()

        tool_calls_used = 0

        for iteration in range(
            1,
            context.policy.max_iterations + 1,
        ):

            # 1. Request the next LLM response.
            try:
                assistant_message = await self.provider.generate(
                    messages=messages,
                    tools=tool_contracts,
                )

            except Exception as exc:
                raise AgentProviderError(
                    "The financial assistant is temporarily unable "
                    "to process your request."
                ) from exc

            # 2. Validate the provider response.\
            self._validate_assistant_message(assistant_message)

            messages.append(assistant_message)

            # 3. No tool calls means the assistant has finished.
            if not assistant_message.tool_calls:

                answer = assistant_message.content or ""

                self.response_grounding_validator.validate(
                    answer=answer,
                    evidence_tracker=evidence_tracker,
                )

                answer = self.response_sanitizer.sanitize(
                    answer
                )



                if not answer:
                    raise AgentOrchestrationError(
                        "The assistant returned an empty response."
                    )

                return AgentResponse(
                    request_id=context.request_id,
                    answer=answer,
                    tool_calls_used=tool_calls_used,
                    iterations=iteration,
                )

            requested_tool_calls = len(
                assistant_message.tool_calls
            )

            remaining_tool_calls = (
                context.policy.max_tool_calls - tool_calls_used
            )

            # 4. Reject the entire batch if it exceeds the budget.
            if requested_tool_calls > remaining_tool_calls:
                raise AgentOrchestrationError(
                    "The agent exceeded the maximum allowed "
                    "number of tool calls."
                )

            # 5. Execute approved tools sequentially.
            for tool_call in assistant_message.tool_calls:

                result = await self.tool_executor.execute(
                    tool_call=tool_call,
                    context=context,
                )

                evidence_tracker.record(result)

                tool_calls_used+= 1

                # 6. Append the tool result to the conversation.
                messages.append(
                    AgentMessage(
                        role="tool",
                        tool_call_id=result.call_id,
                        tool_name=result.tool_name,
                        content=serialize_tool_result(result),
                    )
                )

        # 7. The iteration budget has been exhausted.
        raise AgentOrchestrationError(
            "The agent reached its maximum number of iterations."
        )


    @staticmethod
    def _validate_assistant_message(
        message: AgentMessage,
    ) -> None:
        """
        Validate the structure of an assistant response.
        """

        if not isinstance(message, AgentMessage):
            raise AgentOrchestrationError(
                "The provider returned an invalid message."
            )

        if message.role != "assistant":
            raise AgentOrchestrationError(
                "The provider returned an unexpected message role."
            )

        call_ids = [
            tool_call.call_id
            for tool_call in message.tool_calls 
        ]

        if len(call_ids) != len(set(call_ids)):
            raise AgentOrchestrationError(
                "The provider returned duplicate tool call IDs."
            )

       