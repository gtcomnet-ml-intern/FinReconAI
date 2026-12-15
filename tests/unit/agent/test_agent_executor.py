from typing import Any
from uuid import uuid4

import pytest
from pydantic import BaseModel

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.domain.tool_call import AgentToolCall
from app.modules.agent.tools.base import BaseFinancialTool
from app.modules.agent.tools.executor import FinancialToolExecutor
from app.modules.agent.tools.registry import FinancialToolRegistry
from app.modules.agent.schemas.tool_contracts import (
    FinancialToolContract,
)

class DummyInput(BaseModel):
    value: int 

class DummyTool(BaseFinancialTool):
    contract = FinancialToolContract(
        name="dummy_tool",
        description="A test tool.",
        input_schema=DummyInput,
    )

    async def execute(
        self,
        *,
        arguments: BaseModel,
        context: AgentExecutionContext,
    ) -> dict[str, Any]:
        return {
            "value": arguments.value,
            "account_id": str(context.account_id),
        }

class FailingTool(DummyTool):
    async def execute(
        self,
        *,
        arguments: BaseModel,
        context: AgentExecutionContext,
    ) -> dict[str, Any]:
        raise RuntimeError("Internal database details")


@pytest.fixture
def context():
    return AgentExecutionContext(account_id=uuid4())

@pytest.fixture
def registry():
    result = FinancialToolRegistry()
    result.register(DummyTool())
    return result

@pytest.fixture
def executor(registry):
    return FinancialToolExecutor(registry)

@pytest.mark.asyncio
async def test_executor_executes_registered_tool(
    executor,
    context,
):
    call = AgentToolCall(
        call_id="call_1",
        tool_name="dummy_tool",
        arguments={"value": 10},
    )

    result = await executor.execute(
        tool_call=call,
        context=context,
    )

    assert result.success is True
    assert result.data["value"] == 10
    assert result.data["account_id"] == str(context.account_id)


@pytest.mark.asyncio
async def test_executor_rejects_unknown_tool(
    executor,
    context,
):
    call = AgentToolCall(
        call_id="call_2",
        tool_name="unknown_tool",
        arguments={},
    )

    result = await executor.execute(
        tool_call=call,
        context=context,
    )

    assert result.success is False
    assert result.error == "TOOL_NOT_FOUND"

@pytest.mark.asyncio
async def test_executor_rejects_invalid_payments(
    executor,
    context,
):
    call = AgentToolCall(
        call_id="call_3",
        tool_name="dummy_tool",
        arguments={"valu": "not-an-integer"},
    )

    result = await executor.execute(
        tool_call=call,
        context=context,
    )

    assert result.success is False
    assert result.error == "INVALID_TOOL_ARGUMENTS"

@pytest.mark.asyncio
async def test_exector_rejects_account_id_from_llm(
    executor,
    context, 
):
    call = AgentToolCall(
        call_id="call_4",
        tool_name="dummy_tool",
        arguments={
            "value": 10,
            "account_id": str(uuid4()),
        },
    )

    result = await executor.execute(
        tool_call=call,
        context=context,
    )

    assert result.success is False
    assert result.error == "ACCOUNT_CONTEXT_NOT_ALLOWED"

@pytest.mark.asyncio
async def test_executor_does_not_expose_internal_exceptions(
    context,
):
    registry = FinancialToolRegistry()
    registry.register(FailingTool())

    executor = FinancialToolExecutor(registry)

    call = AgentToolCall(
        call_id="call_5",
        tool_name="dummy_tool",
        arguments={"value": 10},
    )

    result = await executor.execute(
        tool_call=call,
        context=context,
    )

    assert result.success is False
    assert result.error == "TOOL_EXECUTION_FAILED"
    assert "Internal database details" not in str(result)

@pytest.mark.asyncio
async def test_executor_preserves_call_id(
    executor,
    context,
):
    call = AgentToolCall(
        call_id="openai_call_123",
        tool_name="dummy_tool",
        arguments={"value": 10},
    )

    result = await executor.execute(
        tool_call=call,
        context=context,
    )

    assert result.call_id == "openai_call_123"