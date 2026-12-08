from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.analytics.schemas.analytics import (
    CurrencyAnalytics,
    FinancialSummary,
    TransactionStatusBreakdown,
)
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.services.period_comparison import (
    FinancialPeriodComparisonService,
)

@pytest.fixture
def service():
    return FinancialPeriodComparisonService()

@pytest.fixture
def account_id():
    return uuid4()

def make_period(start_day: int, end_day: int):
    return AnalyticsPeriod(
        start_at=datetime(
            2026, 11, start_day, tzinfo=timezone.utc  
        ),
        end_at=datetime(
            2026, 11, end_day, tzinfo=timezone.utc 
        ),
    )

def make_summary(
    account_id,
    period,
    *,
    transaction_count=2,
    credit_count=1,
    debit_count=1,
    credit_amount="5000",
    debit_amount="2000",
    status="SUCCESSFUL",
    status_count=None,
    currency="NGN",
):
    if status_count is None:
        status_count = transaction_count

    currencies = []

    if transaction_count > 0:
        currencies.append(
            CurrencyAnalytics(
                currency=currency,
                total_transaction_count=transaction_count,
                credit_count=credit_count,
                debit_count=debit_count,
                total_credit_amount=Decimal(credit_amount),
                total_debit_amount=Decimal(debit_amount),
                net_movement=(
                    Decimal(credit_amount) - Decimal(debit_amount)
                ),
            )
        )

    statuses = []

    if status_count > 0:
        statuses.append(
            TransactionStatusBreakdown(
                status=status,
                transaction_count=status_count,
                credit_amount=Decimal(credit_amount),
                debit_amount=Decimal(debit_amount),
            )
        )

    return FinancialSummary(
        account_id=account_id,
        period=period,
        total_transaction_count=transaction_count,
        currencies=currencies,
        status_breakdown=statuses,
    )

def test_compare_financial_metrics(
    service,
    account_id,
):
    previous = make_summary(
        account_id,
        make_period(1, 16),
        credit_amount="10000",
        debit_amount="4000",
    )

    current = make_summary(
        account_id,
        make_period(16, 30),
        credit_amount="15000",
        debit_amount="6000",
    )

    result = service.compare(
        previous=previous,
        current=current,
    )

    currency = result.currencies[0]

    assert currency.total_credit_amount.previous_value == Decimal("10000")
    assert currency.total_credit_amount.current_value == Decimal("15000")
    assert currency.total_credit_amount.absolute_change == Decimal("5000")
    assert currency.total_credit_amount.percentage_change == Decimal("50")

    assert currency.total_debit_amount.absolute_change == Decimal("2000")
    assert currency.net_movement.previous_value == Decimal("6000")
    assert currency.net_movement.current_value == Decimal("9000")


def test_calculates_negative_percentage_change(
    service,
    account_id,
):
    previous = make_summary(
        account_id,
        make_period(1, 16),
        credit_amount="10000",
        debit_amount="2000",
    )

    current = make_summary(
        account_id,
        make_period(16, 30),
        credit_amount="5000",
        debit_amount="2000",
    )

    result = service.compare(
        previous=previous,
        current=current,
    )

    metric = result.currencies[0].total_credit_amount

    assert metric.absolute_change == Decimal("-5000")
    assert metric.percentage_change == Decimal("-50")


def test_percentage_change_is_none_when_previous_value_is_zero(
    service,
    account_id,
):
    previous = make_summary(
        account_id,
        make_period(1, 16),
        transaction_count=0,
    )

    current = make_summary(
        account_id,
        make_period(16, 30),
        transaction_count=2,
        credit_count=2,
        debit_count=0,
        credit_amount="5000",
        debit_amount="0",
    )

    result = service.compare(
        previous=previous,
        current=current,
    )

    metric = result.currencies[0].total_credit_amount

    assert metric.previous_value == Decimal("0")
    assert metric.current_value == Decimal("5000")
    assert metric.absolute_change == Decimal("5000")
    assert metric.percentage_change is None


def test_compares_currencies_without_mixing_them(
    service,
    account_id,
):
    previous = make_summary(
        account_id,
        make_period(1, 16),
        currency="NGN",
    )

    current = make_summary(
        account_id,
        make_period(16, 30),
        currency="USD",
        credit_amount="100",
        debit_amount="20",
    )

    result = service.compare(
        previous=previous,
        current=current,
    )

    assert [item.currency for item in result.currencies] == [
        "NGN",
        "USD",
    ]

    ngn = result.currencies[0]
    usd = result.currencies[1]

    assert ngn.total_credit_amount.current_value == Decimal("0")
    assert usd.total_credit_amount.previous_value == Decimal("0")
    assert usd.total_credit_amount.current_value == Decimal("100")


def test_compares_status_counts(
    service,
    account_id,
):
    previous = make_summary(
        account_id,
        make_period(1, 16),
        status="SUCCESSFUL",
        status_count=2,
    )

    current = make_summary(
        account_id,
        make_period(16, 30),
        status="PENDING",
        status_count=2,
    )

    result = service.compare(
        previous=previous,
        current=current,
    )

    statuses = {
        item.status: item.transaction_count
        for item in result.statuses
    }

    assert statuses["SUCCESSFUL"].previous_value == Decimal("2")
    assert statuses["SUCCESSFUL"].current_value == Decimal("0")

    assert statuses["PENDING"].previous_value == Decimal("0")
    assert statuses["PENDING"].current_value == Decimal("2")

def test_rejects_summaries_from_different_accounts(service):
    previous = make_summary(
        uuid4(),
        make_period(1, 16),
    )

    current = make_summary(
        uuid4(),
        make_period(16, 30),
    )

    with pytest.raises(
        ValueError,
        match="different accounts"
    ):
        service.compare(
            previous=previous,
            current=current,
        )

def test_returns_account_and_period_metadata(
    service,
    account_id,
):
    previous_period = make_period(1, 16)
    current_period = make_period(16, 30)

    result = service.compare(
        previous=make_summary(account_id, previous_period),
        current=make_summary(account_id, current_period),
    )

    assert result.account_id == account_id
    assert result.previous_period == previous_period
    assert result.current_period == current_period
    assert result.transaction_count.previous_value == Decimal("2")
    assert result.transaction_count.current_value == Decimal("2")
