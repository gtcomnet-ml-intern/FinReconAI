import pytest

from app.modules.agent.domain.tool_call import AgentToolResult
from app.modules.agent.services.evidence_tracker import (
    FinancialEvidenceTracker,
)
from app.modules.agent.services.response_grounding import (
    AgentResponseGroundingValidator,
    UngroundedResponseError,
)


@pytest.fixture
def tracker():
    evidence = FinancialEvidenceTracker()

    evidence.record(
        AgentToolResult(
            call_id="call_123",
            tool_name="get_financial_summary",
            success=True,
            data={"transaction_count": 10},
        )
    )

    return evidence


@pytest.fixture
def validator():
    return AgentResponseGroundingValidator()


def test_accepts_valid_evidence_reference(validator, tracker):
    answer = (
        "Your account recorded 10 transactions. "
        "[evidence:call_123]"
    )

    validator.validate(
        answer=answer,
        evidence_tracker=tracker,
    )


def test_rejects_response_without_evidence_reference(
    validator,
    tracker,
):
    with pytest.raises(UngroundedResponseError):
        validator.validate(
            answer="Your account recorded 10 transactions.",
            evidence_tracker=tracker,
        )


def test_rejects_unknown_evidence_reference(validator, tracker):
    answer = (
        "Your account recorded 10 transactions. "
        "[evidence:unknown_call]"
    )

    with pytest.raises(UngroundedResponseError):
        validator.validate(
            answer=answer,
            evidence_tracker=tracker,
        )


def test_allows_non_tool_response_when_no_evidence_exists(
    validator,
):
    tracker = FinancialEvidenceTracker()

    validator.validate(
        answer="Hello! How can I help?",
        evidence_tracker=tracker,
    )
