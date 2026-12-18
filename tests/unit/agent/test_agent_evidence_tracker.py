import pytest

from app.modules.agent.domain.tool_call import AgentToolResult
from app.modules.agent.services.evidence_tracker import (
    FinancialEvidenceTracker,
)


def test_records_successful_tool_result():
    tracker = FinancialEvidenceTracker()

    result = AgentToolResult(
        call_id="call_123",
        tool_name="get_financial_summary",
        success=True,
        data={"transaction_count": 10},
    )

    tracker.record(result)

    record = tracker.get("call_123")

    assert record is not None
    assert record.tool_name == "get_financial_summary"
    assert record.data["transaction_count"] == 10


def test_does_not_record_failed_tool_result():
    tracker = FinancialEvidenceTracker()

    result = AgentToolResult(
        call_id="call_456",
        tool_name="get_financial_summary",
        success=False,
        error="TOOL_EXECUTION_FAILED",
    )

    tracker.record(result)

    assert tracker.get("call_456") is None
    assert tracker.has_evidence() is False


def test_rejects_duplicate_evidence_call_id():
    tracker = FinancialEvidenceTracker()

    result = AgentToolResult(
        call_id="call_123",
        tool_name="get_financial_summary",
        success=True,
        data={"transaction_count": 10},
    )

    tracker.record(result)

    with pytest.raises(ValueError):
        tracker.record(result)
