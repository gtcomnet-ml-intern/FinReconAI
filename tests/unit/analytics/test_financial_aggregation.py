from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.services.financial_aggregation import (
    FinancialAggregationService,
    FinancialAggregationAccumulator,
)

@pytest.fixture
def service():
    return FinancialAggregationService()

@pytest.fixture
def account_id():
    return uuid4()

@pytest.fixture
def period():
    return AnalyticsPeriod(
        start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )

def make_transaction(
    *,
    account_id,
    amount="1000.00",
    currency="NGN",
    transaction_type="CREDIT",
    status="SUCCESSFUL",
    created_at=None,
    transaction_id=None,
):
    return SimpleNamespace(
        id=transaction_id or uuid4(),
        account_id=account_id,
        amount=Decimal(amount),
        currency=currency,
        transaction_type=transaction_type,
        status=status,
        created_at=created_at or datetime(
            2026, 11, 15, tzinfo=timezone.utc
        ),
    )

def make_record(
    *,
    account_id,
    amount="1000.00",
    transaction_type="CREDIT",
    currency="NGN",
    status="SUCCESSFUL",
    created_at=None,
    transaction_id=None,
):
    return SimpleNamespace(
        id=transaction_id or uuid4(),
        account_id=account_id,
        amount=Decimal(amount),
        transaction_type=transaction_type,
        currency=currency,
        status=status,
        created_at=created_at or datetime(
            2026, 11, 5, tzinfo=timezone.utc
        ),
    )

def test_accumulator_processes_transactions_incrementally(
    period,
):
    account_id = uuid4()

    accumulator = FinancialAggregationAccumulator(
        account_id=account_id,
        period=period,
    )

    accumulator.add(
        make_record(
            account_id=account_id,
            amount="1000.25",
            transaction_type="CREDIT",
        )
    )

    accumulator.add(
        make_record(
            account_id=account_id,
            amount="250.10",
            transaction_type="DEBIT",
        )
    )

    summary = accumulator.build()

    assert summary.total_transaction_count == 2

    ngn = summary.currencies[0]

    assert ngn.total_credit_amount == Decimal("1000.25")
    assert ngn.total_debit_amount == Decimal("250.10")
    assert ngn.net_movement == Decimal("750.15")


def test_accumulator_builds_consistent_summary_after_multiple_batches(
    period,
):
    account_id = uuid4()

    accumulator = FinancialAggregationAccumulator(
        account_id=account_id,
        period=period,
    )

    first_batch = [
        make_record(account_id=account_id, amount="100"),
        make_record(
            account_id=account_id,
            amount="50",
            transaction_type="DEBIT",
        ),
    ]

    second_batch = [
        make_record(account_id=account_id, amount="200"),
        make_record(
            account_id=account_id,
            amount="75",
            transaction_type="DEBIT",
        ),
    ]

    for transaction in first_batch:
        accumulator.add(transaction)

    for transaction in second_batch:
        accumulator.add(transaction)

    summary = accumulator.build()

    assert summary.total_transaction_count == 4

    ngn = summary.currencies[0]

    assert ngn.total_credit_amount == Decimal("300")
    assert ngn.total_debit_amount == Decimal("125")
    assert ngn.net_movement == Decimal("175")

def test_accumulator_rejects_duplicate_transaction_ids(
    period,
):
    account_id = uuid4()
    transaction_id = uuid4()

    accumulator = FinancialAggregationAccumulator(
        account_id=account_id,
        period=period,
    )

    first = make_record(
        account_id=account_id,
        transaction_id=transaction_id,
    )

    duplicate = make_record(
        account_id=account_id,
        transaction_id=transaction_id,
    )

    accumulator.add(first)

    with pytest.raises(ValueError, match="Duplicate transaction ID"):
        accumulator.add(duplicate)

def test_aggregation_service_uses_accumulator(
    period,
):
    account_id = uuid4()

    transactions = [
        make_record(
            account_id=account_id,
            amount="500",
        ),
        make_record(
            account_id=account_id,
            amount="100",
            transaction_type="DEBIT",
        ),
    ]

    service = FinancialAggregationService()

    summary = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
    )

    assert summary.total_transaction_count == 2
    assert summary.currencies[0].net_movement == Decimal("400")

def test_aggregates_credits_and_debits(
    service,
    account_id,
    period,
):
    transactions = [
        make_transaction(
            account_id=account_id,
            amount="5000.00",
            transaction_type="CREDIT",
        ),
        make_transaction(
            account_id=account_id,
            amount="2000.00",
            transaction_type="DEBIT",
        ),
        make_transaction(
            account_id=account_id,
            amount="3000.00",
            transaction_type="CREDIT",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
    )

    assert result.total_transaction_count == 3

    analytics = result.currencies[0]

    assert analytics.currency == "NGN"
    assert analytics.total_transaction_count == 3
    assert analytics.credit_count == 2
    assert analytics.debit_count == 1
    assert analytics.total_credit_amount == Decimal("8000.00")
    assert analytics.total_debit_amount == Decimal("2000.00")
    assert analytics.net_movement == Decimal("6000.00")

def test_aggregates_multiple_currencies_separately(
    service,
    account_id,
    period,
):
    transactions = [
        make_transaction(
            account_id=account_id,
            amount="5000",
            currency="NGN",
        ),
        make_transaction(
            account_id=account_id,
            amount="100",
            currency="USD",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
    )

    assert result.total_transaction_count == 2
    assert len(result.currencies) == 2

    by_currency = {
        item.currency: item for item in result.currencies
    }

    assert by_currency["NGN"].total_credit_amount == Decimal("5000")
    assert by_currency["USD"].total_credit_amount == Decimal("100")

def test_aggregate_transaction_statuses(
    service,
    account_id,
    period,
):
    transactions = [
        make_transaction(
            account_id=account_id,
            amount="1000",
            status="SUCCESSFUL",
        ),
        make_transaction(
            account_id=account_id,
            amount="500",
            status="PENDING",
            transaction_type="DEBIT",
        ),
        make_transaction(
            account_id=account_id,
            amount="200",
            status="FAILED",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
    )

    by_status = {
        item.status: item for item in result.status_breakdown
    }

    assert by_status["SUCCESSFUL"].transaction_count == 1
    assert by_status["SUCCESSFUL"].credit_amount == Decimal("1000")

    assert by_status["PENDING"].transaction_count == 1
    assert by_status["PENDING"].debit_amount == Decimal("500")

    assert by_status["FAILED"].transaction_count == 1
    assert by_status["FAILED"].credit_amount == Decimal("200")

def test_excludes_transactions_before_period(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        created_at=datetime(
            2026, 10, 31, 23, 59, tzinfo=timezone.utc 
        ),
    )

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[transaction],
    )

    assert result.total_transaction_count == 0
    assert result.currencies == []

def test_excludes_transaction_at_exclusive_end_boundary(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        created_at=datetime(
            2026, 12, 1, 0, 0, tzinfo=timezone.utc 
        ),
    )

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[transaction],
    )

    assert result.total_transaction_count == 0

def test_includes_transaction_at_start_boundary(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        created_at=period.start_at,
    )

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[transaction],
    )

    assert result.total_transaction_count == 1


def test_rejects_transaction_from_another_account(
    service,
    account_id,
    period,
):
    transaction  = make_transaction(
        account_id=uuid4(),
    )

    with pytest.raises(
        ValueError,
        match="does not belong to the requested account",
    ):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[transaction],
        )

def test_rejects_duplicate_transaction_ids(
    service,
    account_id,
    period,
):
    transaction_id = uuid4()

    transactions = [
        make_transaction(
            account_id=account_id,
            transaction_id=transaction_id,
        ),
        make_transaction(
            account_id=account_id,
            transaction_id=transaction_id,
        ),
    ]

    with pytest.raises(ValueError, match="Duplicate transaction ID"):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=transactions,
        )

def test_rejects_naive_transaction_datetime(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        created_at=datetime(2026, 11, 15),
    )

    with pytest.raises(
        ValueError,
        match="created_at must be timezone-aware", 
    ):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[transaction],
        )

def test_rejects_invalid_transaction_type(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        transaction_type="TRANSFER",
    )

    with pytest.raises(
        ValueError,
        match="Transaction type must be CREDIT or DEBIT", 
    ):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[transaction], 
        )

def test_rejects_non_positive_amount(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        amount="0",
    )

    with pytest.raises(
        ValueError,
        match="Transaction amount must be greater than zero",
    ):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[transaction],
        )

def test_empty_period_returns_zero_summary(
    service,
    account_id,
    period,
):
    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=[],
    )

    assert result.account_id == account_id
    assert result.total_transaction_count == 0
    assert result.currencies == []
    assert result.status_breakdown == []

def test_perserves_decimal_precision(
    service,
    account_id,
    period,
):
    transactions = [
        make_transaction(
            account_id=account_id,
            amount="0.10",
        ),
        make_transaction(
            account_id=account_id,
            amount="0.20",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
    )

    assert (
        result.currencies[0].total_credit_amount
        == Decimal("0.30")
    )

def test_aggregates_reversed_transactions_separately(
    service,
    account_id,
    period,
):
    transactions = [
        make_transaction(
            account_id=account_id,
            amount="1500",
            status="REVERSED",
        ),
        make_transaction(
            account_id=account_id,
            amount="2000",
            status="SUCCESSFUL",
        ),
    ]

    result = service.aggregate(
        account_id=account_id,
        period=period,
        transactions=transactions,
    )

    by_status = {
        item.status: item
        for item in result.status_breakdown
    }

    assert by_status["REVERSED"].transaction_count == 1
    assert by_status["REVERSED"].credit_amount == Decimal("1500")

    assert by_status["SUCCESSFUL"].transaction_count == 1

def test_rejects_invalid_currency(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        currency="NAIRA",
    )

    with pytest.raises(ValueError):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[transaction],
        )

def test_rejects_blanks_transaction_status(
    service,
    account_id,
    period,
):
    transaction = make_transaction(
        account_id=account_id,
        status=" ",
    )

    with pytest.raises(ValueError):
        service.aggregate(
            account_id=account_id,
            period=period,
            transactions=[transaction]
        )