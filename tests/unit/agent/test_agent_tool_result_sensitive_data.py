import json

from app.modules.agent.domain.tool_call import AgentToolResult
from app.modules.agent.services.tool_result_serializer import (
    ToolResultSerializer,
)

def test_serializer_redacts_credentials_before_llm_receives_result():
    result = AgentToolResult(
        call_id="call_123",
        tool_name="get_reconciliation",
        success=True,
        data={
            "found": True,
            "evidence": {
                "description": "password=secret123",
                "amount": "5000.00",
            },
        },
    )

    serializer = ToolResultSerializer()

    serialized = serializer.serialize(result)
    payload = json.loads(serialized)

    assert "secret123" not in serialized
    assert "[REDACTED]" in serialized

    assert payload["data_classification"] == (
        "UNTRUSTED_FINANCIAL_DATA"
    )

    assert (
        payload["result"]["data"]["evidence"]["amount"]
        == "5000.00"
    )

def test_serializer_preserves_untrusted_data_classification():
    result = AgentToolResult(
        call_id="call_456",
        tool_name="get_financial_summary",
        success=True,
        data={"currency": "NGN"},
    )

    serialized = ToolResultSerializer().serialize(result)

    payload = json.loads(serialized)

    assert payload["data_classification"] == (
        "UNTRUSTED_FINANCIAL_DATA"
    )