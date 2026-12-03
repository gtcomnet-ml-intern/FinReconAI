from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import(
    DiscrepancyType,
    FindingSeverity,
    ReconciliationMatchStatus,
    ReconciliationRunStatus,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationFinding,
    ReconciliationMatch,
    ReconciliationResult,
    ReconciliationSummary,
)
from app.modules.reconciliation.services.reconciliation_orchestrator import(
    ReconciliationOrchestrator,
)

@pytest.fixture
def account_id():
    return uuid4()

@pytest.fixture
def transaction(account_id):
    now = datetime.now(timezone.utc)

    return Transaction(
        id=uuid4(),
        account_id=account_id,
        reference="TXN-001",
        amount=Decimal("5000.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESS",
        description=None,   
        created_at=now,
        updated_at=now,
    )

@pytest.fixture
def matching_service():
    return Mock()

@pytest.fixture
def duplicate_detector():
    return Mock()

@pytest.fixture
def missing_detector():
    return Mock()

@pytest.fixture
def orchestrator(
    matching_service,
    duplicate_detector,
    missing_detector,
):
    return ReconciliationOrchestrator(
        matching_service=matching_service,
        duplicate_detector=duplicate_detector,
        missing_detector=missing_detector,
    )

def make_matching_result(account_id, matches=None, findings=None):
    now = datetime.now(timezone.utc)

    return ReconciliationResult(
        account_id=account_id,
        source_name="source",
        comparison_name="comparison",
        status=ReconciliationRunStatus.COMPLETED,
        started_at=now,
        completed_at=now,
        summary=ReconciliationSummary(
            source_transaction_count=0,
            comparison_transaction_count=0,
        ),
        matches=matches or [],
        findings=findings or [],
    )

def test_orchestrator_returns_consolidated_result(
    orchestrator,
    matching_service,
    duplicate_detector,
    missing_detector,
    account_id,
    transaction,
):
    matching_result = make_matching_result(
        account_id,
        findings=[
            ReconciliationFinding(
                discrepancy_type=DiscrepancyType.AMOUNT_MISMATCH,
                severity=FindingSeverity.WARNING,
                description="Amount mismatch",
                source_transaction_ids=[transaction.id],
                comparison_transaction_ids=[uuid4()],
            )
        ],
    )

    matching_service.match.return_value = matching_result
    duplicate_detector.detect.return_value = []
    missing_detector.detect.return_value = []

    result = orchestrator.reconcile(
        account_id=account_id,
        source_transactions=[transaction],
        comparison_transactions=[],
    )

    assert result.account_id == account_id
    assert result.status == ReconciliationRunStatus.COMPLETED
    assert result.summary.source_transaction_count == 1
    assert result.summary.comparison_transaction_count == 0
    assert result.summary.discrepancy_count == 1


def test_orchestrator_calls_all_detection_services(
    orchestrator,
    matching_service,
    duplicate_detector,
    missing_detector,
    account_id,
    transaction,
):
    matching_service.match.return_value = make_matching_result(account_id)
    duplicate_detector.detect.return_value = []
    missing_detector.detect.return_value = []

    orchestrator.reconcile(
        account_id=account_id,
        source_transactions=[transaction],
        comparison_transactions=[],
        source_name="fintech",
        comparison_name="bank_statement",
    )

    matching_service.match.assert_called_once()
    assert duplicate_detector.detect.call_count == 2
    missing_detector.detect.assert_called_once()


def test_orchestrator_does_not_duplicate_missing_findings(
    orchestrator,
    matching_service,
    duplicate_detector,
    missing_detector,
    account_id,
    transaction,
):
    matching_missing_finding = ReconciliationFinding(
        discrepancy_type=DiscrepancyType.MISSING_IN_COMPARISON,
        severity=FindingSeverity.WARNING,
        description="Missing from comparison.",
    )

    dedicated_missing_finding = ReconciliationFinding(
        discrepancy_type=DiscrepancyType.MISSING_IN_COMPARISON,
        severity=FindingSeverity.WARNING,
        description="Missing from comparison.",
        transaction_ids=[transaction.id],
    )

    matching_service.match.return_value = make_matching_result(
        account_id,
        findings=[matching_missing_finding],
    )
    duplicate_detector.detect.return_value = []
    missing_detector.detect.return_value = [dedicated_missing_finding]

    result = orchestrator.reconcile(
        account_id=account_id,
        source_transactions=[transaction],
        comparison_transactions=[],
    )

    missing_findings = [
        finding 
        for finding in result.findings
        if finding.discrepancy_type
        == DiscrepancyType.MISSING_IN_COMPARISON
    ]

    assert len(missing_findings) == 1
    assert result.summary.unmatched_source_count == 1

def test_orchestrator_counts_matched_pairs_with_discrepancies(
    orchestrator,
    matching_service,
    duplicate_detector,
    missing_detector,
    account_id,
    transaction,
):
    match = ReconciliationMatch(
        source_transaction_id=transaction.id,
        comparison_transaction_id=uuid4(),
        status=ReconciliationMatchStatus.DISCREPANCY,
        discrepancies=[DiscrepancyType.AMOUNT_MISMATCH],
    )

    matching_service.match.return_value = make_matching_result(
        account_id,
        matches=[match],
    )
    duplicate_detector.detect.return_value = []
    missing_detector.detect.return_value = []

    result = orchestrator.reconcile(
        account_id=account_id,
        source_transactions=[transaction],
        comparison_transactions=[transaction],
    )

    assert result.summary.matched_count == 1
    assert result.matches[0].status == ReconciliationMatchStatus.DISCREPANCY

def test_orchestrator_aggregates_duplicate_findings(
    orchestrator,
    duplicate_detector,
    matching_service,
    missing_detector,
    account_id,
    transaction,
):
    duplicate_finding = ReconciliationFinding(
        discrepancy_type=DiscrepancyType.DUPLICATE_CANDIDATE,
        severity=FindingSeverity.WARNING,
        description="Duplicate transaction candidate.",
        transaction_ids=[transaction.id, uuid4()],
    )

    matching_service.match.return_value = make_matching_result(account_id)
    duplicate_detector.detect.return_value = [duplicate_finding]
    missing_detector.detect.return_value = []

    result = orchestrator.reconcile(
        account_id=account_id,
        source_transactions=[transaction],
        comparison_transactions=[],
    )

    assert result.summary.duplicate_candidate_count == 2
    assert result.summary.discrepancy_count == 0
    assert len(result.findings) == 2

