from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAIError,
)
from pydantic import BaseModel, SecretStr

from app.modules.agent.providers.openai_provider import (
    LLMProviderConnectionError,
    LLMProviderError,
    LLMProviderResponseError,
    OpenAIProvider,
)
from app.modules.agent.domain.tool_call import AgentToolCall
from app.modules.agent.domain.messages import AgentMessage

PROVIDER_MODULE = "app.modules.agent.providers.openai_provider"

MODEL = "gpt-test-model"

pytestmark = pytest.mark.asyncio

# HELPERS

class MatchInput(BaseModel):
    ledger_id: str
    tolerance: float = 0.01

def make_contract(name: str = "match_transactions") -> SimpleNamespace:
    """Stand-in for FinancialToolContract.
    
    The provider only reads ``name``, ``description`` and 
    ``input_schema.model_json_schema()``. ``execute`` is a mock so tests can
    prove the provider never runs tools.
    """
    return SimpleNamespace(
        name=name,
        description="Match ledger entries against bank transactions.",
        input_schema=MatchInput,
        execute=MagicMock(name="execute"),
    )

def make_tool_call(call_id: str, name: str, arguments: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )

def make_response(
    content: str | None = None,
    tool_calls: list[SimpleNamespace] | None = None,
) -> SimpleNamespace:
    # SimpleNamespace (not MagicMock) so a mistyped attribute raises
    # AttributeError instead of silently returning a mock.
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])

def make_request() -> httpx.Request:
    return httpx.Request("POST", "https://api.openai.com/v1/chat/completions")

# Fixtures

@pytest.fixture
def create_mock() -> AsyncMock:
    return AsyncMock()

@pytest.fixture
def provider(create_mock: AsyncMock) -> OpenAIProvider:
    with patch(f"{PROVIDER_MODULE}.AsyncOpenAI") as client_cls:
        client_cls.return_value.chat.completions.create = create_mock
        return OpenAIProvider(
            api_key=SecretStr("sk-test"),
            model=MODEL,
            timeout_seconds=5.0,
        )

USER_MESSAGES = [AgentMessage(role="user", content="Reconcile March.")]

# Construction

def test_constructor_unwraps_secret_and_sets_timeout() -> None:
    with patch(f"{PROVIDER_MODULE}.AsyncOpenAI") as client_cls:
        OpenAIProvider(
            api_key=SecretStr("sk-secret"),
            model=MODEL,
            timeout_seconds=12.5,
        )

    client_cls.assert_called_once_with(api_key="sk-secret", timeout=12.5)


# Response mapping

async def test_text_response_returns_assistant_message(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(content="All accounts match.")

    result = await provider.generate(messages=USER_MESSAGES, tools=[])

    assert isinstance(result, AgentMessage)
    assert result.role == "assistant"
    assert result.content == "All accounts match."
    assert not result.tool_calls

async def test_tool_call_response_maps_id_name_and_arguments(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(
        content=None,
        tool_calls=[
            make_tool_call(
                "call_abc123",
                "match_transactions",
                '{"ledger_id": "L-42", "tolerance": 0.5}',
            )
        ],
    )

    result = await provider.generate(
        messages=USER_MESSAGES, tools=[make_contract()]
    )

    assert result.role == "assistant"
    assert len(result.tool_calls) == 1

    call = result.tool_calls[0]
    assert isinstance(call, AgentToolCall)
    assert call.call_id == "call_abc123"
    assert call.tool_name == "match_transactions"
    assert call.arguments == {"ledger_id": "L-42", "tolerance": 0.5}


async def test_provider_does_not_execute_tool_calls(
    provider: OpenAIProvider, create_mock:AsyncMock
) -> None:
    contract = make_contract()
    create_mock.return_value = make_response(
        tool_calls=[
            make_tool_call(
                "call_1", "match_transactions", '{"ledger_id": "L-1"}'
            )
        ],
    )

    result = await provider.generate(messages=USER_MESSAGES, tools=[contract])

    # The provider only translates: thte call is returned, never run,
    # and no follow-up request is made with a tool result.
    assert result.tool_calls[0].tool_name == "match_transactions"
    contract.execute.assert_not_called()
    assert create_mock.await_count == 1


# Request building

async def test_parallel_tool_calls_disabled_and_model_passed(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(content="ok")

    await provider.generate(messages=USER_MESSAGES, tools=[make_contract()])

    kwargs = create_mock.await_args.kwargs
    assert kwargs["parallel_tool_calls"] is False
    assert kwargs["model"] == MODEL

async def test_tool_choice_is_none_when_no_tools(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(content="ok")

    await provider.generate(messages=USER_MESSAGES, tools=[])

    kwargs = create_mock.await_args.kwargs
    assert kwargs["tools"] is None
    assert kwargs["tool_choice"] == "none"


async def test_tool_choice_is_auto_when_tools_present(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(content="ok")

    await provider.generate(messages=USER_MESSAGES, tools=[make_contract()])

    assert create_mock.await_args.kwargs["tool_choice"] == "auto"

async def test_multiple_messages_serialized_preserving_roles_and_content(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(content="done")
    messages = [
        AgentMessage(role="system", content="You are a reconciliation agent."),
        AgentMessage(role="user", content="Check ledger L-42."),
        AgentMessage(
            role="assistant",
            content=None,
            tool_calls=(
                AgentToolCall(
                    call_id="call_1",
                    tool_name="match_transactions",
                    arguments={"ledger_id": "L-42"},
                ),
            ),
        ),
        AgentMessage(
            role="tool",
            content='{"matched": 12}',
            tool_call_id="call_1",
        ),
        AgentMessage(role="assistant", content="12 entries matched."),
    ]

    await provider.generate(messages=messages, tools=[])

    sent = create_mock.await_args.kwargs["messages"]
    assert [m["role"] for m in sent] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
    ]

    assert sent[0]["content"] == "You are a reconciliation agent."
    assert sent[1]["content"] == "Check ledger L-42."
    assert sent[4]["content"] == "12 entries matched."

    # Assistant tool-call turn is serialized in OpenAI's wire format.
    assert sent[2]["content"] is None
    assert sent[2]["tool_calls"] == [
        {
            "id": "call_1",
            "type": "function",
            "function": {
                "name": "match_transactions",
                "arguments": json.dumps({"ledger_id": "L-42"}),
            },
        }
    ]

async def test_tool_message_serialization_preserves_tool_call_id(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(content="ok")
    messages = [
        AgentMessage(
            role="tool",
            content='{"status": "reconciled"}',
            tool_call_id="call_xyz",
        )
    ]

    await provider.generate(messages=messages, tools=[])

    assert create_mock.await_args.kwargs["messages"] == [
        {
            "role": "tool",
            "tool_call_id": "call_xyz",
            "content": '{"status": "reconciled"}',
        }
    ]

async def test_tool_message_without_tool_call_id_raises_value_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    messages = [AgentMessage(role="tool", content="result")]

    with pytest.raises(ValueError, match="tool_call_id"):
        await provider.generate(messages=messages, tools=[])

    create_mock.assert_not_awaited()

async def test_unsupported_role_raises_value_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    bad = SimpleNamespace(
        role="narrator", content="hi", tool_calls=(), tool_call_id=None 
    )

    with pytest.raises(ValueError, match="Unsupported message role"):
        await provider.generate(messages=[bad], tools=[])

    create_mock.assert_not_awaited()

async def test_tool_schema_uses_registered_contract_schema(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(content="ok")
    contract = make_contract()

    await provider.generate(messages=USER_MESSAGES, tools=[contract])

    assert create_mock.await_args.kwargs["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "match_transactions",
                "description": "Match ledger entries against bank transactions.",
                "parameters": MatchInput.model_json_schema(),
                "strict": False,
            },
        }
    ]


# Invalid / empty responses

async def test_invalid_json_arguments_raise_response_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = make_response(
        tool_calls=[make_tool_call("call_1", "match_transactions", "{not json}")]
    )

    with pytest.raises(LLMProviderResponseError) as exc_info:
        await provider.generate(messages=USER_MESSAGES, tools=[make_contract()])

    assert isinstance(exc_info.value.__cause__, json.JSONDecodeError)


@pytest.mark.parametrize("raw", ["[1, 2, 3]", '"text"', "42", "null"])
async def test_non_object_json_arguments_raise_response_error(
    provider: OpenAIProvider, create_mock: AsyncMock, raw: str
) -> None:
    create_mock.return_value = make_response(
        tool_calls=[make_tool_call("call_1", "match_transactions", raw)]
    )

    with pytest.raises(LLMProviderResponseError):
        await provider.generate(messages=USER_MESSAGES, tools=[make_contract()])

async def test_no_choices_raises_response_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.return_value = SimpleNamespace(choices=[])

    with pytest.raises(LLMProviderResponseError):
        await provider.generate(messages=USER_MESSAGES, tools=[])

@pytest.mark.parametrize("content", [None, ""])
async def test_empty_assistant_message_raises_response_error(
    provider: OpenAIProvider, create_mock: AsyncMock, content: str | None 
) -> None:
    create_mock.return_value = make_response(content=content, tool_calls=None)

    with pytest.raises(LLMProviderResponseError):
        await provider.generate(messages=USER_MESSAGES, tools=[])


# Provider failures

async def test_connection_error_raises_connection_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    original = APIConnectionError(request=make_request())
    create_mock.side_effect =original

    with pytest.raises(LLMProviderConnectionError) as exc_info:
        await provider.generate(messages=USER_MESSAGES, tools=[])

    assert exc_info.value.__cause__ is original


async def test_timeoout_raises_connection_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    original = APITimeoutError(request=make_request())
    create_mock.side_effect = original

    with pytest.raises(LLMProviderConnectionError) as exc_info:
        await provider.generate(messages=USER_MESSAGES, tools=[])

    assert exc_info.value.__cause__ is original

async def test_api_status_error_raises_sanitized_provider_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    upstream_detail = "Incorrect API key provided: sk-live-SECRET1234"
    request = make_request()
    original = APIStatusError(
        upstream_detail,
        response=httpx.Response(401, request=request),
        body={"error": {"message": upstream_detail}},
    )

    create_mock.side_effect = original

    with pytest.raises(LLMProviderError) as exc_info:
        await provider.generate(messages=USER_MESSAGES, tools=[])

    error = exc_info.value
    # A generic provider error, not a connection or response error.
    assert not isinstance(
        error, (LLMProviderConnectionError, LLMProviderResponseError)
    )
    # Upstream text (which may leak keys or internals) is not exposed.
    assert str(error) == "The LLM provider returned an unsuccessful response."
    assert "SECRET" not in str(error)
    assert error.__cause__ is original


async def test_generic_openai_error_raises_santizied_provider_error(
    provider: OpenAIProvider, create_mock: AsyncMock
) -> None:
    create_mock.side_effect = OpenAIError("internal detail: org-123")

    with pytest.raises(LLMProviderError) as exc_info:
        await provider.generate(messages=USER_MESSAGES, tools=[])

    assert str(exc_info.value) == "The LLM provider request failed."
    assert "org-123" not in str(exc_info.value)