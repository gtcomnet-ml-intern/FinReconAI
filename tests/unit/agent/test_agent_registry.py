from typing import Any

import pytest
from pydantic import BaseModel

from app.modules.agent.tools.base import BaseFinancialTool
from app.modules.agent.tools.registry import (
    FinancialToolRegistry,
    DuplicateToolError,
    ToolNotFoundError,
)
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
        context,
    ) -> dict[str, Any]:
        return {"value": arguments.value}

def test_registry_retrieves_registered_tool():
    registry = FinancialToolRegistry()
    tool = DummyTool()

    registry.register(tool)

    assert registry.get("dummy_tool") is tool

def test_registry_rejects_duplicate_tool():
    registry = FinancialToolRegistry()
    tool = DummyTool()

    registry.register(tool)

    with pytest.raises(DuplicateToolError):
        registry.register(tool)

def test_registry_rejects_unknown_tool():
    registry = FinancialToolRegistry()

    with pytest.raises(ToolNotFoundError):
        registry.get("unknown_tool")

def test_registry_does_not_expose_mutable_interanl_collection():
    registry = FinancialToolRegistry()
    registry.register(DummyTool())

    tools = registry.list_tools()

    assert isinstance(tools,tuple)