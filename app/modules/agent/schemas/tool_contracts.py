from dataclasses import dataclass
from typing import Type

from pydantic import BaseModel

from app.modules.agent.schemas.tool_inputs import (
    GetFinancialSummaryInput,
    GetFinancialTimeSeriesInput,
    CompareFinancialPeriodsInput,
    GetReconciliationInput,
)

@dataclass(frozen=True)
class FinancialToolContract:
    """
    Describes an approved financial tool.

    Execution logic will be implemented separately.
    """

    name: str
    description: str
    input_schema: Type[BaseModel]


GET_FINANCIAL_SUMMARY = FinancialToolContract(
    name="get_financial_summary",
    description=(
        "Retrieve a financial summary for the authenticated "
        "over a specified period. Returns transaction counts, credit "
        "and debit amounts, net movement, currency breakdowns and "
        "transaction status breakdowns. Amounts are kept separate "
        "by currency."
    ),
    input_schema=GetFinancialSummaryInput,
)


GET_FINANCIAL_TIME_SERIES = FinancialToolContract(
    name="get_financial_time_series",
    description=(
        "Retrieve financial trends for the authenticated account "
        "over a specified period. Supports daily, weekly, monthly "
        "and yearly granularity. Returns separate currency and "
        "transaction status breakdowns."
    ),
    input_schema=GetFinancialTimeSeriesInput,
)

COMPARE_FINANCIAL_PERIODS = FinancialToolContract(
    name="compare_financial_periods",
    description=(
        "Compare financial activity across two periods for the "
        "authenticated account. Returns absolute and percentage "
        "changes in transaction counts and monetary metrics. "
        "Currencies are compared separately without FX conversion."
    ),
    input_schema=CompareFinancialPeriodsInput,
)

GET_RECONCILIATION = FinancialToolContract(
    name="get_reconciliation",
    description=(
        "Retrieve an existing reconciliation result belonging to "
        "the authenticated account. Returns reconciliation status, "
        "matched transactions, discrepancies and findings. "
        "This tool does not create or modify reconciliations."
    ),
    input_schema=GetReconciliationInput,
)


FINANCIAL_TOOL_CONTRACTS = (
    GET_FINANCIAL_SUMMARY,
    GET_FINANCIAL_TIME_SERIES,
    COMPARE_FINANCIAL_PERIODS,
    GET_RECONCILIATION,
)