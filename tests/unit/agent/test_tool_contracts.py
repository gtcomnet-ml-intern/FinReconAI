from app.modules.agent.schemas.tool_contracts import (
    FINANCIAL_TOOL_CONTRACTS,
    GET_FINANCIAL_SUMMARY,
    GET_FINANCIAL_TIME_SERIES,
    COMPARE_FINANCIAL_PERIODS,
    GET_RECONCILIATION,
)

def test_all_financial_tool_names_are_unique():
    names = [tool.name for tool in FINANCIAL_TOOL_CONTRACTS]

    assert len(names) == len(set(names))


def test_all_financial_tools_have_descriptions():
    for tool in FINANCIAL_TOOL_CONTRACTS:
        assert tool.description.strip()

def test_all_financial_tools_have_input_schemas():
    for tool in FINANCIAL_TOOL_CONTRACTS:
        assert tool.input_schema is not None
        assert hasattr(tool.input_schema, "model_validate")
        assert hasattr(tool.input_schema, "model_json_schema")


def test_expected_financial_tools_are_registered():
    names = {tool.name for tool in FINANCIAL_TOOL_CONTRACTS}

    assert names == {
        "get_financial_summary",
        "get_financial_time_series",
        "compare_financial_periods",
        "get_reconciliation",
    }

def test_summary_tool_uses_correct_input_schema():
    assert (
        GET_FINANCIAL_SUMMARY.input_schema.__name__
        == "GetFinancialSummaryInput"
    )

def test_time_series_tool_uses_correct_input_schema():
    assert (
        GET_FINANCIAL_TIME_SERIES.input_schema.__name__
        == "GetFinancialTimeSeriesInput"
    )

def test_comparison_tool_uses_correct_input_schema():
    assert (
        COMPARE_FINANCIAL_PERIODS.input_schema.__name__
        == "CompareFinancialPeriodsInput"
    )

def test_tool_contracts_are_immutable():
    import pytest
    from dataclasses import FrozenInstanceError

    with pytest.raises(FrozenInstanceError):
        GET_FINANCIAL_SUMMARY.name = "another_tool"