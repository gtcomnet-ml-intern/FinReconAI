from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import DiscrepancyType
from app.modules.reconciliation.services.discrepancy_detection import (
    TransactionDiscrepancyDetectionService,
)

@pytest.fixture
def account_id():
    return uuid4()

@pytest.fixture
def discrepancy_service():
    return TransactionDiscrepancyDetectionService()

def make_transaction(
    *,
    account_id,
    amount=Decimal("100.00"),
    currency="NGN",
    transaction_type="CREDIT",
    status="SUCCESSFUL",
):
    now = datetime.now(timezone.utc)

    return Transaction(
        id=uuid4(),
        account_id=account_id,
        reference="TXN-001",
        amount=amount,
        currency=currency,
        transaction_type=transaction_type,
        status=status,
        description="Test transaction",
        created_at=now,
        updated_at=now,
    )

def detect_pair(
    service,
    source,
    comparison,
):
    return service.detect(
        source_transaction=source,
        comparison_transaction=comparison,
    )

def test_returns_no_findings_when_transactions_are_identical(
    discrepancy_service,
    account_id,
):
    source = make_transaction(account_id=account_id)
    comparison = make_transaction(account_id=account_id)

    findings = detect_pair(discrepancy_service, source, comparison)

    assert findings == []


def test_detects_amount_mismatch(
    discrepancy_service,
    account_id,
): 
    source = make_transaction(
    account_id=account_id,
    amount=Decimal("100.00"),
    )
    comparison = make_transaction(
        account_id=account_id,
        amount=Decimal("150.00"),
    )

    findings = detect_pair(discrepancy_service, source, comparison)

    assert len(findings) == 1
    assert findings[0].discrepancy_type == DiscrepancyType.AMOUNT_MISMATCH
    assert findings[0].evidence == {
        "source_amount": Decimal("100.00"),
        "comparison_amount": Decimal("150.00"),
    }

def test_detects_currency_mismatch(
    discrepancy_service,
    account_id,
):
    source = make_transaction(account_id=account_id, currency="NGN")
    comparison = make_transaction(account_id=account_id, currency="USD")

    findings = detect_pair(discrepancy_service, source, comparison)

    assert len(findings) == 1
    assert findings[0].discrepancy_type == DiscrepancyType.CURRENCY_MISMATCH

def test_detects_transaction_type_mismatch(
    discrepancy_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        transaction_type="CREDIT",
    )
    comparison = make_transaction(
        account_id=account_id,
        transaction_type="DEBIT",
    )

    findings = detect_pair(discrepancy_service, source, comparison)

    assert len(findings) == 1
    assert (
        findings[0].discrepancy_type
        == DiscrepancyType.TRANSACTION_TYPE_MISMATCH
    )

def test_detects_status_mismatch(
    discrepancy_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        status="PENDING",
    )
    comparison = make_transaction(
        account_id=account_id,
        status="SUCCESSFUL",
    )

    findings = detect_pair(discrepancy_service, source, comparison)

    assert len(findings) == 1
    assert findings[0].discrepancy_type == DiscrepancyType.STATUS_MISMATCH

def test_detects_multiple_discrepancies_in_one_pair(
    discrepancy_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        amount=Decimal("100.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="PENDING",
    )
    comparison = make_transaction(
        account_id=account_id,
        amount=Decimal("200.00"),
        currency="USD",
        transaction_type="DEBIT",
        status="SUCCESSFUL",
    )

    findings = detect_pair(discrepancy_service, source, comparison)

    assert len(findings) == 4

    assert {finding.discrepancy_type for finding in findings} == {
        DiscrepancyType.AMOUNT_MISMATCH,
        DiscrepancyType.CURRENCY_MISMATCH,
        DiscrepancyType.TRANSACTION_TYPE_MISMATCH,
        DiscrepancyType.STATUS_MISMATCH,
    }

def test_preserves_both_transaction_ids(
    discrepancy_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        amount=Decimal("100.00"),
    )
    comparison = make_transaction(
        account_id=account_id,
        amount=Decimal("200.00"),
    )

    findings = detect_pair(discrepancy_service, source, comparison)

    assert findings[0].source_transaction_ids == [source.id]
    assert findings[0].comparison_transaction_ids == [comparison.id]

def test_rejects_transactions_from_different_accounts(
    discrepancy_service,
    account_id,
):
    source = make_transaction(account_id=account_id)
    comparison = make_transaction(account_id=uuid4())

    with pytest.raises(ValueError, match="different accounts"):
        detect_pair(discrepancy_service, source, comparison)


def test_amount_comparison_is_exact(
    discrepancy_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        amount=Decimal("100.00000001"),
    )
    comparison = make_transaction(
        account_id=account_id,
        amount=Decimal("100.00000002"),
    )

    findings = detect_pair(discrepancy_service, source, comparison)

    assert len(findings) == 1
    assert findings[0].discrepancy_type == DiscrepancyType.AMOUNT_MISMATCH

def test_normalizes_currency_type_and_status_case(
    discrepancy_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESSFUL",
    )
    comparison = make_transaction(
        account_id=account_id,
        currency="ngn",
        transaction_type="CREDIT",
        status="successful",
    )

    findings = detect_pair(discrepancy_service, source, comparison)

    assert findings == []