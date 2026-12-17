from unittest.mock import Mock

from app.modules.agent.tools.factory import (
    build_financial_tool_registry,
)

def test_financial_tool_factory_registers_all_approved_tools():
    analytics_service = Mock()
    reconciliation_service = Mock()

    registry = build_financial_tool_registry(
        analytics_service=analytics_service,
        reconciliation_service=reconciliation_service,
    )

    expected_tools = {
        "get_financial_summary",
        "get_financial_time_series",
        "compare_financial_periods",
        "get_reconciliation",
    }

    registered_tools = {
        tool.contract.name
        for tool in registry.list_tools()
    }

    assert registered_tools == expected_tools
    assert len(registry.list_tools()) == 4

    for tool_name in expected_tools:
        assert registry.has_tool(tool_name)