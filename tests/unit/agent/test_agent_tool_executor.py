from typing import Any
from uuid import uuid4

import pytest
from pydantic import BaseModel, ConfigDict

from app.modules.agent.domain.context import (
    AgentExecutionContext,
    AgentExecutionPolicy,
)
from app.modules.agent.domain.tool_call import AgentToolCall
from app.modules.agent.tools.base import BaseFinancialTool
from app.modules.agent.tools.executor import FinancialToolExecutor
from app.modules.agent.tools.registry import FinancialToolRegistry
from app.modules.agent.schemas.tool_contracts import (
    FinancialToolContract,
)

class TestToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    metadata: dict[str, Any] = {}

class FakeFinancialTool(BaseFinancialTool):
    contract = FinancialToolContract(
        name="test_financial_tool",
        description="Test financial tool.",
        input_schema=TestToolInput,
    )

    def __init__(self, output: Any):
        self.output = output
        self.call_count = 0

    async def execute(self, *, arguments, context):
        self.call_count += 1
        if isinstance(self.output, Exception):
            raise self.output
        return self.output

def build_executor(output):
    registry = FinancialToolRegistry()
    tool = FakeFinancialTool(output)
    registry.register(tool)

    return FinancialToolExecutor(registry), tool 

def build_context(max_output_chars=20_000):
    return AgentExecutionContext(
        account_id=uuid4(),
        policy=AgentExecutionPolicy(
            max_tool_output_chars=max_output_chars,
        ),
    )

@pytest.mark.asyncio
async def test_executor_rejects_nested_account_id():
    executor, tool = build_executor({"result": "ok"})

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_1",
            tool_name="test_financial_tool",
            arguments={
                "value": "test",
                "metadata": {
                    "account_id": str(uuid4()),
                },
            },
        ),
        context=build_context(),
    )

    assert result.success is False
    assert result.error == "ACCOUNT_CONTEXT_NOT_ALLOWED"
    assert tool.call_count == 0

@pytest.mark.asyncio
async def test_executor_rejects_unknown_arguments():
    executor, tool = build_executor({"result": "ok"})

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_2",
            tool_name="test_financial_tool",
            arguments={
                "value": "test",
                "unexpected": "value",
            },
        ),
        context=build_context(),
    )

    assert result.success is False
    assert result.error == "INVALID_TOOL_ARGUMENTS"
    assert tool.call_count == 0

@ pytest.mark.asyncio
async def test_executor_rejects_non_dictionary_output():
    executor, _=build_executor(["not", "a", "dictionary"])

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_3",
            tool_name="test_financial_tool",
            arguments={"value": "test"},
        ),
        context=build_context(),
    )

    assert result.success is False
    assert result.error == "INVALID_TOOL_OUTPUT"


@pytest.mark.asyncio
async def test_executor_rejects_oversized_output():
    executor, _ = build_executor({
        "result": "x" * 500,
    })

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_4",
            tool_name="test_financial_tool",
            arguments={"value": "test"},
        ),
        context=build_context(max_output_chars=100),
    )

    assert result.success is False
    assert result.error == "TOOL_OUTPUT_LIMIT_EXCEEDED"

@pytest.mark.asyncio
async def test_executor_rejects_non_json_serializable_output():
    executor, _ = build_executor({
        "result": object(),
    })

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_5",
            tool_name="test_financial_tool",
            arguments={"value": "test"},
        ),
        context=build_context(),
    )

    assert result.success is False
    assert result.error == "TOOL_EXECUTION_FAILED"

@pytest.mark.asyncio
async def test_executor_rejects_non_finite_numeric_output():
    executor, _ = build_executor({
        "result": float("nan"),
    })

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_6",
            tool_name="test_financial_tool",
            arguments={"value": "test"},
        ),
        context=build_context(),
    )

    assert result.success is False
    assert result.error == "TOOL_EXECUTION_FAILED"

@pytest.mark.asyncio
async def test_executor_does_not_expose_internal_exceptions():
    executor, _ = build_executor(
        RuntimeError("Sensitive database connection details",)
    )

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_7",
            tool_name="test_financial_tool",
            arguments={"value": "test"},
        ),
        context=build_context(),
    )

    assert result.success is False
    assert result.error == "TOOL_EXECUTION_FAILED"
    assert "database connection" not in str(result.model_dump())


@pytest.mark.asyncio
async def test_executor_executes_valid_arguments():
    executor, tool = build_executor({
        "total": "5000.00",
        "currency": "NGN",
    })

    result = await executor.execute(
        tool_call=AgentToolCall(
            call_id="call_8",
            tool_name="test_financial_tool",
            arguments={"value": "tesst"},
        ),
        context=build_context(),
    )

    assert result.success is True
    assert result.data == {
        "total": "5000.00",
        "currency": "NGN",
    }

    assert tool.call_count == 1

