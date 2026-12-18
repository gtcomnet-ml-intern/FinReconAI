import json
import asyncio 
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.domain.messages import AgentMessage
from app.modules.agent.domain.tool_call import (
    AgentToolCall,
    AgentToolResult,
)
from app.modules.agent.schemas.agent_request import AgentRequest
from app.modules.agent.services.agent_orchestrator import (
    AgentOrchestrator, 
    AgentOrchestrationError,
    AgentExecutionTimeout,
    AgentProviderError,
)

@pytest.fixture
def context():
    return AgentExecutionContext(
        account_id=uuid4(),
    )

@pytest.fixture
def message_builder():
    return Mock(
        build_initial_messages=Mock(
            return_value=[
                AgentMessage(
                    role="system",
                    content="FinRecon AI system instructions.",
                ),
                AgentMessage(
                    role="user",
                    content="Summarize my financial activity."
                ),
            ]
        )
    )

@pytest.fixture
def sample_request():
    return AgentRequest(
        question="Summarize my financial activity."
    )

@pytest.fixture
def provider():
    return Mock(
        generate=AsyncMock()
    )

@pytest.fixture
def registry():
    registry = Mock()
    registry.list_tools.return_value = []
    return registry


@pytest.fixture
def executor():
    return Mock(
        execute=AsyncMock()
    )

@pytest.fixture
def orchestrator(provider, registry, executor, message_builder):
    return AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=message_builder,
    )

@pytest.mark.asyncio
async def test_returns_final_assistant_response(
    orchestrator,
    provider,
    sample_request,
    context,
):
    provider.generate.return_value = AgentMessage(
        role="assistant",
        content="You recorded 20 transactions."
    )

    result = await orchestrator.run(
        request=sample_request,
        context=context,
    )

    assert result.answer == "You recorded 20 transactions."
    assert result.tool_calls_used == 0
    assert result.iterations == 1 
    assert result.request_id == context.request_id

@pytest.mark.asyncio
async def test_executes_tool_and_returns_final_answer(
    orchestrator,
    provider,
    executor,
    sample_request,
    context,
):
    tool_call = AgentToolCall(
        call_id="call_123",
        tool_name="get_financial_summary",
        arguments={},
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(tool_call,),
        ),
        AgentMessage(
            role="assistant",
            content="Your account recorded 20 transactions. [evidence:call_123]"
        ),
    ]

    executor.execute.return_value = AgentToolResult(
        call_id="call_123",
        tool_name="get_financial_summary",
        success=True,
        data={"total_transaction_count": 20},
    )

    result = await orchestrator.run(
        request=sample_request,
        context=context,
    )

    assert result.tool_calls_used == 1
    assert result.iterations == 2

    executor.execute.assert_awaited_once()

    call_args = executor.execute.await_args.kwargs

    assert call_args["tool_call"] == tool_call
    assert call_args["context"] == context

@pytest.mark.asyncio
async def test_tool_result_is_added_to_conversation(
    orchestrator,
    provider,
    executor,
    sample_request,
    context,
):
    tool_call = AgentToolCall(
        call_id="call_456",
        tool_name="get_financial_summary",
        arguments={},
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(tool_call,), 
        ),
        AgentMessage(
            role="assistant",
            content="Here is your summary. [evidence:call_456]"
        ),
    ]

    executor.execute.return_value = AgentToolResult(
        call_id="call_456",
        tool_name="get_financial_summary",
        success=True,
        data={"Total_transaction_count": 10},
    )

    await orchestrator.run(
        request=sample_request,
        context=context,
    )

    second_call_messages = (
        provider.generate.await_args_list[1].kwargs["messages"]
    )

    tool_messages = [
        message 
        for message in second_call_messages
        if message.role == "tool"
    ]

    assert len(tool_messages) == 1
    assert tool_messages[0].tool_call_id == "call_456"

    content = json.loads(tool_messages[0].content)

    assert content["data_classification"] == "UNTRUSTED_FINANCIAL_DATA"
    assert content["result"]["success"] is True
    assert content["result"]["data"] == {"Total_transaction_count": 10}

@pytest.mark.asyncio
async def test_stops_when_tool_call_limit_is_exceeded(
    orchestrator,
    provider,
    executor,
    sample_request,
):
    context = AgentExecutionContext(
        account_id=uuid4(),
        policy={
            "max_tool_calls": 1,
            "max_iterations": 5,
        },
    )

    provider.generate.return_value = AgentMessage(
        role="assistant",
        tool_calls=(
            AgentToolCall(
                call_id="call_1",
                tool_name="tool_one",
                arguments={},
            ),
            AgentToolCall(
                call_id="call_2",
                tool_name="tool",
                arguments={},
            ),
        ),
    )

    with pytest.raises(
        AgentOrchestrationError,
        match="exceeded the maximum allowed number of tool calls",
    ):
        await orchestrator.run(
            request=sample_request,
            context=context,
        )

    executor.execute.assert_not_called()

@pytest.mark.asyncio
async def test_stops_when_iteration_limit_is_reached(
    orchestrator,
    provider,
    executor,
    sample_request,
):
    context = AgentExecutionContext(
        account_id=uuid4(),
        policy={
            "max_tool_calls": 5,
            "max_iterations": 1,
        },
    )

    provider.generate.return_value = AgentMessage(
        role="assistant",
        tool_calls=(
            AgentToolCall(
                call_id="call_1",
                tool_name="get_financial_summary",
                arguments={},
            ),
        ),
    )

    executor.execute.return_value = AgentToolResult(
        call_id="call_1",
        tool_name="get_financial_summary",
        success=True,
        data={"total_transaction_count": 10},
    )

    with pytest.raises(AgentOrchestrationError, match="maximum number of iterations"):
        await orchestrator.run(
            request=sample_request,
            context=context,
        )

    assert provider.generate.call_count == 1
    assert executor.execute.call_count == 1

@pytest.mark.asyncio
async def test_uses_trusted_context_for_tool_execution(
    orchestrator,
    provider,
    executor,
    sample_request,
    context,
):
    tool_call = AgentToolCall(
        call_id="call_789",
        tool_name="get_financial_summary",
        arguments={},
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(tool_call,),
        ),
        AgentMessage(
            role="assistant",
            content="Summary complete. [evidence:call_789]",
        ),
    ]

    executor.execute.return_value = AgentToolResult(
        call_id="call_789",
        tool_name="get_financial_summary",
        success=True,
        data={},
    )

    await orchestrator.run(
        request=sample_request,
        context=context,
    )

    executor.execute.assert_awaited_once_with(
        tool_call=tool_call,
        context=context,
    )


@pytest.mark.asyncio
async def test_executes_multiple_tool_calls(
    orchestrator,
    provider,
    executor,
    request,
    context,
):
    first_call = AgentToolCall(
        call_id="call_1",
        tool_name="get_financial_summary",
        arguments={},
    )

    second_call = AgentToolCall(
        call_id="call_2",
        tool_name="get_financial_time_series",
        arguments={},
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(first_call, second_call),
        ),
        AgentMessage(
            role="assistant",
            content="Here is your financial analysis. [evidence:call_1] [evidence:call_2].",
        ),
    ]

    executor.execute.side_effect = [
        AgentToolResult(
            call_id="call_1",
            tool_name="get_financial_summary",
            success=True,
            data={"total_transaction_count": 20},
        ),
        AgentToolResult(
            call_id="call_2",
            tool_name="get_financial_time_series",
            success=True,
            data={"bucket_count": 4},
        ),
    ]

    result = await orchestrator.run(
        request=request,
        context=context,
    )

    assert result.tool_calls_used == 2
    assert result.iterations == 2

    assert executor.execute.await_count == 2

    executed_calls = [
        call.kwargs["tool_call"]
        for call in executor.execute.await_args_list
    ]


    assert executed_calls == [first_call, second_call]

@pytest.mark.fixture
async def test_preserves_multiple_tool_results(
    orchestrator,
    provider,
    executor,
    request,
    context,
):
    calls = (
        AgentToolCall(
            call_id="call_1",
            tool_name="get_financial_summary",
            arguments={},
        ),
        AgentToolCall(
            call_id="call_2",
            tool_name="get_financial_time_series",
            arguments={},
        ),
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=calls,
        ),
        AgentMessage(
            role="assistant",
            content="Analysis complete. [evidence:call_1] [evidence:call_2]."
        ),
    ]

    executor.execute.side_effect = [
        AgentToolResult(
            call_id="call_1",
            tool_name="get_financial_summary",
            success=True,
            data={"total_transaction_count": 20},
        ),
        AgentToolResult(
            call_id="call_2",
            tool_name="get_financial_time_series",
            success=True,
            data={"bucket_count": 4},
        ),
    ]

    await orchestrator.run(
        request=request,
        context=context,
    )

    second_messages = (
        provider.generate.await_args_list[1].kwargs["messages"]
    )

    tool_messages = [
        message
        for message in second_messages
        if message.role == "tool"
    ]

    assert len(tool_messages) == 2

    assert [
        message.tool_call_id
        for message in tool_messages
    ] == ["call_1", "call_2"]

    first_result = json.loads(tool_messages[0].content)
    second_result = json.loads(tool_messages[1].content)

    assert first_result["result"]["data"] == {"total_transaction_count": 20}
    assert second_result["result"]["data"] == {"bucket_count": 4}


@pytest.mark.asyncio
async def test_returns_failed_tool_result_to_provider(
    orchestrator,
    provider,
    executor,
    request,
    context,
):
    tool_call = AgentToolCall(
        call_id="call_failure",
        tool_name="get_reconciliation",
        arguments={},
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(tool_call,),
        ),
        AgentMessage(
            role="assistant",
            content="I couldn't retrieve that reconciliation."
        ),
    ]

    executor.execute.return_value = AgentToolResult(
        call_id="call_failure",
        tool_name="get_reconciliation",
        success=False,
        error="TOOL_EXECUTION_FAILED",
    )

    result = await orchestrator.run(
        request=request,
        context=context,
    )

    assert result.tool_calls_used == 1

    second_messages = (
        provider.generate.await_args_list[1].kwargs["messages"]
    )

    tool_message = [
        message
        for message in second_messages
        if message.role == "tool"
    ][0]

    content = json.loads(tool_message.content)

    assert content["result"]["success"] is False
    assert content["result"]["error"] == "TOOL_EXECUTION_FAILED"

@pytest.mark.asyncio
async def test_rejects_duplicate_tool_call_ids(
    orchestrator,
    provider,
    executor,
    request,
    context,
):
    provider.generate.return_value = AgentMessage(
        role="assistant",
        tool_calls=(
            AgentToolCall(
                call_id="duplicate_id",
                tool_name="get_financial_summary",
                arguments={},
            ),
            AgentToolCall(
                call_id="duplicate_id",
                tool_name="get_financial_time_series",
                arguments={},
            ),
        ),
    )

    with pytest.raises(
        AgentOrchestrationError,
        match="The provider returned duplicate",
    ):
        await orchestrator.run(
            request=request,
            context=context,
        )

    executor.execute.assert_not_awaited()

@pytest.mark.asyncio
async def test_rejects_non_assistant_provider_message(
    orchestrator,
    provider,
    executor,
    request,
    context,
):
    provider.generate.return_value = AgentMessage(
        role="user",
        content="Unexpected message."
    )

    with pytest.raises(
        AgentOrchestrationError,
        match="The provider returned an unexpected message role."
    ):
        await orchestrator.run(
            request=request,
            context=context,
        )

    executor.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_raises_execution_timeout(
    orchestrator,
    provider,
    request,
):
    context = AgentExecutionContext(
        account_id=uuid4(),
        policy={
            "max_tool_calls": 5,
            "max_iterations": 5,
            "timeout_seconds": 0.05,
        },
    )

    async def slow_generate(**kwargs):
        await asyncio.sleep(1)

    provider.generate.side_effect = slow_generate 

    with pytest.raises(AgentExecutionTimeout):
        await orchestrator.run(
            request=request,
            context=context,
        )

@pytest.mark.asyncio
async def test_provider_failure_is_santized(
    orchestrator,
    provider,
    request,
    context,
):
    provider.generate.side_effect = RuntimeError(
        "Sensitive internal provider details"
    )

    with pytest.raises(AgentProviderError) as exc_info:
        await orchestrator.run(
            request=request,
            context=context,
        )

    assert (
        "Sensitive internal provider details"
        not in str(exc_info.value)
    )

@pytest.mark.asyncio
async def test_rejects_batch_exceeding_remaining_tool_budget(
    orchestrator,
    provider,
    executor,
    request,
):
    context = AgentExecutionContext(
        account_id=uuid4(),
        policy={
            "max_tool_calls": 2,
            "max_iterations": 5,
        },
    )

    first_call = AgentToolCall(
        call_id="call_1",
        tool_name="get_financial_summary",
        arguments={},
    )

    second_call = AgentToolCall(
        call_id="call_2",
        tool_name="get_financial_time_series",
        arguments={},
    )

    third_call = AgentToolCall(
        call_id="call_3",
        tool_name="compare_financial_periods",
        arguments={},
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(first_call,),
        ),
        AgentMessage(
            role="assistant",
            tool_calls=(second_call, third_call),
        ),
    ]

    executor.execute.return_value = AgentToolResult(
        call_id="call_1",
        tool_name="get_financial_summary",
        success=True,
        data={"total_transaction_count": 10},
    )

    with pytest.raises(
        AgentOrchestrationError,
        match="maximum allowed number of tool calls",
    ):
        await orchestrator.run(
            request=request,
            context=context,
        )

    # Only the first tool call should have executed.
    assert executor.execute.await_count == 1

    executor.execute.assert_awaited_once_with(
        tool_call=first_call,
        context=context,
    )


@pytest.mark.asyncio
async def test_timeout_cancels_provider_operation(
    orchestrator,
    provider,
    request,
):
    context = AgentExecutionContext(
        account_id=uuid4(),
        policy={
            "max_tool_calls": 5,
            "max_iterations": 5,
            "timeout_seconds": 0.05
        },
    )

    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def slow_generate(**kwargs):
        started.set()

        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.set()
            raise

    provider.generate.side_effect = slow_generate

    with pytest.raises(AgentExecutionTimeout):
        await orchestrator.run(
            request=request,
            context=context,
        )

    assert started.is_set()
    assert cancelled.is_set()


@pytest.mark.asyncio
async def test_orchestrator_sanitizes_final_answer(
    orchestrator,
    request,
    context,
    provider,
):
    provider.generate.return_value = AgentMessage(
        role="assistant",
        content=(
            "Your financial summary is ready. "
            "Internal api_key=sk-secret123"
        ),
    )

    response = await orchestrator.run(
        request=request,
        context=context,
    )

    assert "sk-secret123" not in response.answer
    assert "[REDACTED]" in response.answer
    assert "Your financial summary is ready." in response.answer

@pytest.mark.asyncio
async def test_orchestrator_rejects_answer_that_becomes_empty(
    orchestrator,
    request,
    context,
    provider,
):
    provider.generate.return_value = AgentMessage(
        role="assistant",
        content="   ",
    )

    with pytest.raises(AgentOrchestrationError):
        await orchestrator.run(
            request=request,
            context=context,
        )

