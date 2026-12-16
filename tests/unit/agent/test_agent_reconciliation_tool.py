from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.schemas.tool_inputs import GetReconciliationInput
from app.modules.agent.tools.financial.reconciliation import (
    ReconciliationRetrievalTool,
)


@pytest.fixture 
def context():
    return AgentExecutionContext(account_id=uuid4())

@pytest.fixture
def reconciliation_id():
    return uuid4()

@pytest.fixture
def reconciliation_run(context, reconciliation_id):
    now = datetime.now(timezone.utc)

    return SimpleNamespace(
        id=reconciliation_id,
        account_id=context.account_id,
        source_name="fintech_app",
        comparison_name="bank_statement",
        status="COMPLETED",
        started_at=now,
        completed_at=now,
        source_transaction_count=10,
        comparison_transaction_count=10,
        matched_count=8,
        unmatched_source_count=1,
        unmatched_comparison_count=1,
        duplicate_candidate_count=0,
        discrepancy_count=2,
        matches=[
            SimpleNamespace(
                source_transaction_id=uuid4(),
                comparison_transaction_id=uuid4(),
                status="MATCHED",
                strategy="EXACT_REFERENCE",
                discrepancies=[],
            )
        ],
        findings=[
            SimpleNamespace(
                id=uuid4(),
                discrepancy_type="AMOUNT_MISMATCH",
                severity="WARNING",
                description="Transaction amounts differ.",
                source_transaction_ids=[str(uuid4())],
                comparison_transaction_ids=[str(uuid4())],
                transaction_ids=[],
                evidence={"source_amount": "100.00"},
            )
        ],
    )

@pytest.fixture
def reconciliation_service():
    return SimpleNamespace(
        get_run=AsyncMock(),
    )


@pytest.mark.asyncio
async def test_retrieval_tool_returns_reconciliation(
    context,
    reconciliation_id,
    reconciliation_run,
    reconciliation_service,
):
    reconciliation_service.get_run.return_value = reconciliation_run

    tool = ReconciliationRetrievalTool(reconciliation_service)

    result = await tool.execute(
        arguments=GetReconciliationInput(
            reconciliation_id=reconciliation_id,
        ),
        context=context,
    )

    reconciliation_service.get_run.assert_awaited_once_with(
        account_id=context.account_id,
        reconciliation_id=reconciliation_id,
    )

    assert result["found"] is True
    assert result["reconciliation"]["id"] == str(reconciliation_id)
    assert result["reconciliation"]["summary"]["matched_count"] == 8
    assert len(result["reconciliation"]["matches"]) == 1
    assert len(result["reconciliation"]["findings"]) == 1

@pytest.mark.asyncio
async def test_retrieval_tool_returns_not_found(
    context,
    reconciliation_id,
    reconciliation_service,
):
    reconciliation_service.get_run.return_value = None

    tool = ReconciliationRetrievalTool(reconciliation_service)

    result = await tool.execute(
        arguments=GetReconciliationInput(
            reconciliation_id=reconciliation_id,
        ),
        context=context,
    )

    assert result ==  {
        "found": False,
        "message": "Reconciliation was not found.",
    }

@pytest.mark.asyncio
async def test_retrieval_tool_uses_authenticated_account(
    context,
    reconciliation_id,
    reconciliation_run,
    reconciliation_service,
):
    reconciliation_service.get_run.return_value = reconciliation_run

    tool = ReconciliationRetrievalTool(reconciliation_service)

    await tool.execute(
        arguments=GetReconciliationInput(
            reconciliation_id=reconciliation_id,
        ),
        context=context,
    )

    kwargs = reconciliation_service.get_run.await_args.kwargs

    assert kwargs["account_id"] == context.account_id
    assert kwargs["account_id"] != uuid4()