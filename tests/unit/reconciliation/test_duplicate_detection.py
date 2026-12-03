
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
)
from app.modules.reconciliation.services.duplicate_detection import (
    TransactionDuplicateDetectionService,
)


@pytest.fixture
def account_id():
    return uuid4()


@pytest.fixture
def duplicate_service():
    return TransactionDuplicateDetectionService()


def make_transaction(
    *,
    account_id,
    reference="TXN-001",
    amount=Decimal("100.00"),
    currency="NGN",
    transaction_type="CREDIT",
    status="SUCCESSFUL",
    transaction_id=None,
):
    now = datetime.now(timezone.utc)

    return Transaction(
        id=transaction_id or uuid4(),
        account_id=account_id,
        reference=reference,
        amount=amount,
        currency=currency,
        transaction_type=transaction_type,
        status=status,
        description="Test transaction",
        created_at=now,
        updated_at=now,
    )


def test_detects_duplicate_transactions(
    duplicate_service,
    account_id,
):
    first = make_transaction(account_id=account_id)
    second = make_transaction(account_id=account_id)

    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=[first, second],
    )

    assert len(findings) == 1

    finding = findings[0]

    assert finding.discrepancy_type == DiscrepancyType.DUPLICATE_CANDIDATE
    assert finding.severity == FindingSeverity.WARNING
    assert set(finding.transaction_ids) == {
        first.id,
        second.id,
    }
    assert finding.evidence["candidate_count"] == 2


def test_normalizes_reference_case_and_whitespace(
    duplicate_service,
    account_id,
):
    first = make_transaction(
        account_id=account_id,
        reference=" TXN-ABC ",
    )
    second = make_transaction(
        account_id=account_id,
        reference="txn-abc",
    )

    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=[first, second],
    )

    assert len(findings) == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount": Decimal("101.00")},
        {"currency": "USD"},
        {"transaction_type": "DEBIT"},
        {"reference": "TXN-002"},
    ],
)
def test_does_not_flag_different_fingerprints(
    duplicate_service,
    account_id,
    overrides,
):
    first = make_transaction(account_id=account_id)
    second = make_transaction(
        account_id=account_id,
        **overrides,
    )

    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=[first, second],
    )

    assert findings == []


def test_status_does_not_affect_duplicate_fingerprint(
    duplicate_service,
    account_id,
):
    first = make_transaction(
        account_id=account_id,
        status="PENDING",
    )
    second = make_transaction(
        account_id=account_id,
        status="SUCCESSFUL",
    )

    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=[first, second],
    )

    assert len(findings) == 1


def test_detects_multiple_duplicate_groups(
    duplicate_service,
    account_id,
):
    first_group = [
        make_transaction(account_id=account_id, reference="TXN-001"),
        make_transaction(account_id=account_id, reference="TXN-001"),
    ]

    second_group = [
        make_transaction(
            account_id=account_id,
            reference="TXN-002",
            amount=Decimal("500.00"),
        ),
        make_transaction(
            account_id=account_id,
            reference="TXN-002",
            amount=Decimal("500.00"),
        ),
        make_transaction(
            account_id=account_id,
            reference="TXN-002",
            amount=Decimal("500.00"),
        ),
    ]

    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=first_group + second_group,
    )

    assert len(findings) == 2

    candidate_counts = sorted(
        finding.evidence["candidate_count"]
        for finding in findings
    )

    assert candidate_counts == [2, 3]


def test_does_not_flag_a_single_transaction(
    duplicate_service,
    account_id,
):
    transaction = make_transaction(account_id=account_id)

    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=[transaction],
    )

    assert findings == []


def test_ignores_empty_references(
    duplicate_service,
    account_id,
):
    first = make_transaction(
        account_id=account_id,
        reference=" ",
    )
    second = make_transaction(
        account_id=account_id,
        reference="",
    )

    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=[first, second],
    )

    assert findings == []


def test_rejects_transaction_from_another_account(
    duplicate_service,
    account_id,
):
    transaction = make_transaction(account_id=uuid4())

    with pytest.raises(ValueError, match="different account"):
        duplicate_service.detect(
            account_id=account_id,
            transactions=[transaction],
        )


def test_rejects_duplicate_transaction_ids(
    duplicate_service,
    account_id,
):
    transaction_id = uuid4()

    first = make_transaction(
        account_id=account_id,
        transaction_id=transaction_id,
    )
    second = make_transaction(
        account_id=account_id,
        transaction_id=transaction_id,
    )

    with pytest.raises(ValueError, match="duplicate transaction IDs"):
        duplicate_service.detect(
            account_id=account_id,
            transactions=[first, second],
        )


def test_empty_dataset_returns_no_findings(
    duplicate_service,
    account_id,
):
    findings = duplicate_service.detect(
        account_id=account_id,
        transactions=[],
    )

    assert findings == []
