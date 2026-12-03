
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    ReconciliationMatchStatus,
)
from app.modules.reconciliation.services.transaction_matching import (
    TransactionMatchingService,
)


@pytest.fixture
def account_id():
    return uuid4()


@pytest.fixture
def matching_service():
    return TransactionMatchingService()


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


def test_matches_transactions_with_same_reference_and_attributes(
    matching_service,
    account_id,
):
    source = make_transaction(account_id=account_id, reference="TXN-001")
    comparison = make_transaction(
        account_id=account_id,
        reference="txn-001",
    )

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source],
        comparison_transactions=[comparison],
    )

    assert len(result.matches) == 1
    assert result.matches[0].status == ReconciliationMatchStatus.MATCHED
    assert result.matches[0].discrepancies == []
    assert result.summary.matched_count == 1
    assert result.findings == []


def test_normalizes_reference_whitespace_and_case(
    matching_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        reference="  TXN-ABC  ",
    )
    comparison = make_transaction(
        account_id=account_id,
        reference="txn-abc",
    )

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source],
        comparison_transactions=[comparison],
    )

    assert len(result.matches) == 1
    assert result.matches[0].status == ReconciliationMatchStatus.MATCHED


def test_detects_amount_mismatch(
    matching_service,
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

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source],
        comparison_transactions=[comparison],
    )

    assert len(result.matches) == 1
    assert result.matches[0].status == ReconciliationMatchStatus.DISCREPANCY
    assert (
        DiscrepancyType.AMOUNT_MISMATCH
        in result.matches[0].discrepancies
    )


def test_detects_multiple_attribute_mismatches(
    matching_service,
    account_id,
):
    source = make_transaction(
        account_id=account_id,
        amount=Decimal("100.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESSFUL",
    )
    comparison = make_transaction(
        account_id=account_id,
        amount=Decimal("200.00"),
        currency="USD",
        transaction_type="DEBIT",
        status="PENDING",
    )

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source],
        comparison_transactions=[comparison],
    )

    discrepancies = result.matches[0].discrepancies

    assert result.matches[0].status == ReconciliationMatchStatus.DISCREPANCY
    assert set(discrepancies) == {
        DiscrepancyType.AMOUNT_MISMATCH,
        DiscrepancyType.CURRENCY_MISMATCH,
        DiscrepancyType.TRANSACTION_TYPE_MISMATCH,
        DiscrepancyType.STATUS_MISMATCH,
    }


def test_detects_transaction_missing_from_comparison(
    matching_service,
    account_id,
):
    source = make_transaction(account_id=account_id)

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source],
        comparison_transactions=[],
    )

    assert result.matches == []
    assert result.summary.unmatched_source_count == 1
    assert (
        result.findings[0].discrepancy_type
        == DiscrepancyType.MISSING_IN_COMPARISON
    )


def test_detects_transaction_missing_from_source(
    matching_service,
    account_id,
):
    comparison = make_transaction(account_id=account_id)

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[],
        comparison_transactions=[comparison],
    )

    assert result.matches == []
    assert result.summary.unmatched_comparison_count == 1
    assert (
        result.findings[0].discrepancy_type
        == DiscrepancyType.MISSING_IN_SOURCE
    )


def test_skips_ambiguous_reference_in_source_dataset(
    matching_service,
    account_id,
):
    source_one = make_transaction(account_id=account_id)
    source_two = make_transaction(account_id=account_id)
    comparison = make_transaction(account_id=account_id)

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source_one, source_two],
        comparison_transactions=[comparison],
    )

    assert result.matches == []
    assert len(result.findings) == 1
    assert (
        result.findings[0].discrepancy_type
        == DiscrepancyType.AMBIGUOUS_REFERENCE
    )
    assert len(result.findings[0].source_transaction_ids) == 2
    assert len(result.findings[0].comparison_transaction_ids) == 1


def test_skips_ambiguous_reference_in_comparison_dataset(
    matching_service,
    account_id,
):
    source = make_transaction(account_id=account_id)
    comparison_one = make_transaction(account_id=account_id)
    comparison_two = make_transaction(account_id=account_id)

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source],
        comparison_transactions=[comparison_one, comparison_two],
    )

    assert result.matches == []
    assert len(result.findings) == 1
    assert (
        result.findings[0].discrepancy_type
        == DiscrepancyType.AMBIGUOUS_REFERENCE
    )


def test_rejects_transactions_from_another_account(
    matching_service,
    account_id,
):
    source = make_transaction(account_id=uuid4())
    comparison = make_transaction(account_id=account_id)

    with pytest.raises(ValueError, match="different account"):
        matching_service.match(
            account_id=account_id,
            source_transactions=[source],
            comparison_transactions=[comparison],
        )


def test_rejects_duplicate_transaction_ids_within_dataset(
    matching_service,
    account_id,
):
    transaction_id = uuid4()

    source_one = make_transaction(
        account_id=account_id,
        transaction_id=transaction_id,
    )
    source_two = make_transaction(
        account_id=account_id,
        transaction_id=transaction_id,
    )

    with pytest.raises(ValueError, match="duplicate transaction IDs"):
        matching_service.match(
            account_id=account_id,
            source_transactions=[source_one, source_two],
            comparison_transactions=[],
        )


def test_handles_empty_datasets(
    matching_service,
    account_id,
):
    result = matching_service.match(
        account_id=account_id,
        source_transactions=[],
        comparison_transactions=[],
    )

    assert result.matches == []
    assert result.findings == []
    assert result.summary.source_transaction_count == 0
    assert result.summary.comparison_transaction_count == 0
    assert result.summary.matched_count == 0
    assert result.summary.discrepancy_count == 0


def test_reports_empty_reference_as_invalid(
    matching_service,
    account_id,
):
    source = make_transaction(account_id=account_id, reference="   ")

    result = matching_service.match(
        account_id=account_id,
        source_transactions=[source],
        comparison_transactions=[],
    )

    assert result.matches == []
    assert len(result.findings) == 1
    assert (
        result.findings[0].discrepancy_type
        == DiscrepancyType.INVALID_REFERENCE
    )
