from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
    MatchStrategy,
    ReconciliationRunStatus,
    ReconciliationMatchStatus,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationFinding,
    ReconciliationMatch,
    ReconciliationResult,
    ReconciliationSummary,
)

def test_reconciliation_match_schema():
    source_id = uuid4()
    comparison_id = uuid4()

    match = ReconciliationMatch(
        source_transaction_id=source_id,
        comparison_transaction_id=comparison_id,
        status=ReconciliationMatchStatus.MATCHED,
    )

    assert match.source_transaction_id == source_id
    assert match.comparison_transaction_id == comparison_id
    assert match.strategy == MatchStrategy.EXACT_REFERENCE
    assert match.discrepancies == []

def test_reconciliation_match_can_contain_discrepancies():
    match = ReconciliationMatch(
        source_transaction_id=uuid4(),
        comparison_transaction_id=uuid4(),
        status=ReconciliationMatchStatus.DISCREPANCY,
        discrepancies=[
            DiscrepancyType.AMOUNT_MISMATCH,
        ],
    )

    assert (
        DiscrepancyType.AMOUNT_MISMATCH
        in match.discrepancies
    )

def test_reconciliation_finding_schema():
    source_id = uuid4()
    comparison_id = uuid4()

    finding = ReconciliationFinding(
        discrepancy_type=DiscrepancyType.AMOUNT_MISMATCH,
        severity=FindingSeverity.ERROR,
        description="Transaction amounts do not match.",
        source_transaction_ids=[source_id],
        comparison_transaction_ids=[comparison_id],
        evidence={
            "source_amount": Decimal("50000.00"),
            "comparison_amount": Decimal("45000.00"),
            "difference": Decimal("5000.00"),
        },
    )

    assert finding.discrepancy_type == (
        DiscrepancyType.AMOUNT_MISMATCH
    )
    assert finding.evidence["difference"] == Decimal("5000.00")
    assert finding.id is not None

def test_reconciliation_summary_schema():
    summary = ReconciliationSummary(
        source_transaction_count=100,
        comparison_transaction_count=95,
        matched_count=90,
        unmatched_source_count=10,
        unmatched_comparison_count=5,
        duplicate_candidate_count=2,
        discrepancy_count=3, 
    )

    assert summary.source_transaction_count == 100
    assert summary.matched_count == 90
    assert summary.discrepancy_count == 3

def test_reconciliation_summary_rejects_negative_counts():
    with pytest.raises(ValidationError):
        ReconciliationSummary(
            source_transaction_count=-1,
            comparison_transaction_count=0,
        )

def test_reconciliation_result_schema():
    account_id = uuid4()
    now = datetime.now(timezone.utc)

    result = ReconciliationResult(
        account_id=account_id,
        source_name="fintech_app",
        comparison_name="bank_statement",
        started_at=now,
        completed_at=now,
        summary=ReconciliationSummary(
            source_transaction_count=10,
            comparison_transaction_count=10,
            match_count=10,
        ),
    )

    assert result.account_id == account_id
    assert result.status == ReconciliationRunStatus.COMPLETED
    assert result.matches == []
    assert result.findings == []

def test_reconciliation_result_defaults_to_completed():
    now = datetime.now(timezone.utc)

    result = ReconciliationResult(
        account_id=uuid4(),
        source_name="fintech_app",
        started_at=now,
        completed_at=now,
        summary=ReconciliationSummary(
            source_transaction_count=0,
            comparison_transaction_count=0,
        ),
    )

    assert result.status == ReconciliationRunStatus.COMPLETED