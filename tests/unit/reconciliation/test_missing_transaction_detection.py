
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import DiscrepancyType
from app.modules.reconciliation.services.missing_transaction_detection import (
    TransactionMissingDetectionService,
)


@pytest.fixture
def detector():
    return TransactionMissingDetectionService()


@pytest.fixture
def account_id():
    return uuid4()


def make_transaction(
    account_id,
    reference="TXN-001",
    amount="5000.00",
):
    now = datetime.now(timezone.utc)

    return Transaction(
        id=uuid4(),
        account_id=account_id,
        reference=reference,
        amount=Decimal(amount),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESS",
        description=None,
        created_at=now,
        updated_at=now,
    )


def test_detects_transaction_missing_from_comparison(
    detector, account_id
):
    source = [make_transaction(account_id, "TXN-001")]
    comparison = []

    findings = detector.detect(
        account_id=account_id,
        source_transactions=source,
        comparison_transactions=comparison,
    )

    assert len(findings) == 1
    assert findings[0].discrepancy_type == (
        DiscrepancyType.MISSING_IN_COMPARISON
    )
    assert findings[0].transaction_ids == [source[0].id]


def test_detects_transaction_missing_from_source(
    detector, account_id
):
    source = []
    comparison = [make_transaction(account_id, "TXN-002")]

    findings = detector.detect(
        account_id=account_id,
        source_transactions=source,
        comparison_transactions=comparison,
    )

    assert len(findings) == 1
    assert findings[0].discrepancy_type == (
        DiscrepancyType.MISSING_IN_SOURCE
    )
    assert findings[0].transaction_ids == [comparison[0].id]


def test_does_not_flag_transaction_present_in_both_datasets(
    detector, account_id
):
    source = [make_transaction(account_id, "TXN-001")]
    comparison = [make_transaction(account_id, "txn-001")]

    findings = detector.detect(
        account_id=account_id,
        source_transactions=source,
        comparison_transactions=comparison,
    )

    assert findings == []


def test_normalizes_whitespace_and_case(
    detector, account_id
):
    source = [make_transaction(account_id, " TXN-001 ")]
    comparison = [make_transaction(account_id, "txn-001")]

    findings = detector.detect(
        account_id=account_id,
        source_transactions=source,
        comparison_transactions=comparison,
    )

    assert findings == []


def test_does_not_flag_blank_references_as_missing(
    detector, account_id
):
    source = [make_transaction(account_id, "   ")]
    comparison = []

    findings = detector.detect(
        account_id=account_id,
        source_transactions=source,
        comparison_transactions=comparison,
    )

    assert findings == []


def test_does_not_infer_missing_from_ambiguous_reference(
    detector, account_id
):
    source = [
        make_transaction(account_id, "TXN-001"),
        make_transaction(account_id, "TXN-001"),
    ]
    comparison = []

    findings = detector.detect(
        account_id=account_id,
        source_transactions=source,
        comparison_transactions=comparison,
    )

    assert findings == []


def test_rejects_transaction_from_another_account(
    detector, account_id
):
    source = [make_transaction(uuid4(), "TXN-001")]

    with pytest.raises(ValueError, match="different account"):
        detector.detect(
            account_id=account_id,
            source_transactions=source,
            comparison_transactions=[],
        )


def test_rejects_duplicate_transaction_ids(
    detector, account_id
):
    transaction = make_transaction(account_id, "TXN-001")

    with pytest.raises(ValueError, match="Duplicate transaction ID"):
        detector.detect(
            account_id=account_id,
            source_transactions=[transaction, transaction],
            comparison_transactions=[],
        )
