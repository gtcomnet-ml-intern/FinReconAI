import json
from collections.abc import Sequence
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    OpenAIError,
)
from pydantic import SecretStr

from app.modules.agent.domain.messages import AgentMessage
from app.modules.agent.domain.tool_call import AgentToolCall
from app.modules.agent.schemas.tool_contracts import FinancialToolContract
from app.modules.agent.providers.base import BaseLLMProvider

class LLMProviderError(Exception):
    """Base exception for LLM provider failures."""

class LLMProviderConnectionError(LLMProviderError):
    """Raised when the provider cannot be reached."""

class LLMProviderResponseError(LLMProviderError):
    """Raised when the provider returns an unusable response."""

class OpenAIProvider(BaseLLMProvider):

    def __init__(
        self,
        *,
        api_key: SecretStr,
        model: str,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.model = model
        self.client = AsyncOpenAI(
            api_key=api_key.get_secret_value(),
            timeout=timeout_seconds,
        )

    async def generate(
        self,
        *,
        messages: Sequence[AgentMessage],
        tools: Sequence[FinancialToolContract],
    ) -> AgentMessage:

        request_messages = [
            self._serialize_message(message)
            for message in messages 
        ]

        request_tools = [
            self._serialize_tool(contract)
            for contract in tools 
        ]

        try: 
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=request_messages,
                tools=request_tools or None,
                tool_choice="auto" if request_tools else "none",
                parallel_tool_calls=False, 
            )

        except (APIConnectionError, APITimeoutError) as exc:
            raise LLMProviderConnectionError(
                "Unable to communicate with the LLM provider."
            ) from exc 

        except APIStatusError as exc:
            raise LLMProviderError(
                "The LLM provider returned an unsuccessful response."
            ) from exc

        except OpenAIError as exc:
            raise LLMProviderError(
                "The LLM provider request failed."
            ) from exc 

        if not response.choices:
            raise LLMProviderResponseError(
                "The LLM provider returned no response choices."
            )

        choice = response.choices[0]
        assistant_message = choice.message

        tool_calls = tuple(
            AgentToolCall(
                call_id=tool_call.id,
                tool_name=tool_call.function.name,
                arguments=self._parse_arguments(
                    tool_call.function.arguments
                ),
            )
            for tool_call in (assistant_message.tool_calls or [])
        )

        if not assistant_message.content and not tool_calls:
            raise LLMProviderResponseError(
                "The LLM provider returned an empty assistant response."
            )

        return AgentMessage(
            role="assistant",
            content=assistant_message.content,
            tool_calls=tool_calls,
        )

    @staticmethod
    def _serialize_message(
        message: AgentMessage,
    ) -> dict[str, Any]:

        if message.role in ("system", "user"):
            return {
                "role": message.role,
                "content": message.content or "",
            }

        if message.role == "assistant":
            result: dict[str, Any] = {
                "role": "assistant",
                "content": message.content,
            }

            if message.tool_calls:
                result["tool_calls"] = [
                    {
                        "id": call.call_id,
                        "type": "function",
                        "function": {
                            "name": call.tool_name,
                            "arguments": json.dumps(
                                call.arguments,
                                ensure_ascii=False,
                            ),
                        },
                    }
                    for call in message.tool_calls 
                ]

            return result

        if message.role == "tool":
            if not message.tool_call_id:
                raise ValueError(
                    "Tool message must include tool_call_id."
                )

            return {
                "role": "tool",
                "tool_call_id": message.tool_call_id,
                "content": message.content or "",
            }

        raise ValueError(
            f"Unsupported message role: {message.role}" 
        )

    @staticmethod
    def _serialize_tool(
        contract: FinancialToolContract,
    ) -> dict[str, Any]:

        return {
            "type": "function",
            "function": {
                "name": contract.name,
                "description": contract.description,
                "parameters": (
                    contract.input_schema.model_json_schema()
                ),
                "strict": False,
            },
        }

    @staticmethod
    def _parse_arguments(raw_arguments: str) -> dict[str, Any]:
        try:
            arguments = json.loads(raw_arguments)
        except json.JSONDecodeError as exc:
            raise LLMProviderResponseError(
                "The model returned invalid tool-call arguments."
            ) from exc

        if not isinstance(arguments, dict):
            raise LLMProviderResponseError(
                "Tool-call arguments must be a JSON object."
            )

        return arguments