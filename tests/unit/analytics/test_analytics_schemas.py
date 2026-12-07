import pytest
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from app.modules.analytics.schemas.analytics import (
    CurrencyAnalytics,
    FinancialSummary,
    TransactionStatusBreakdown,
)
from app.modules.analytics.schemas.period import AnalyticsPeriod

def test_currency_analytics():
    analytics = CurrencyAnalytics(
        currency="ngn",
        total_transaction_count=3,
        credit_count=2,
        debit_count=1,
        total_credit_amount=Decimal("5000.00"),
        total_debit_amount=Decimal("2000.00"),
        net_movement=Decimal("3000.00"),
    )

    assert analytics.currency == "NGN"
    assert analytics.net_movement == Decimal("3000.00")

def test_currency_analytics_rejects_incorrect_net_movement():
    with pytest.raises(ValueError, match="net_movement must equal"):
        CurrencyAnalytics(
            currency="NGN",
            total_transaction_count=2,
            credit_count=1,
            debit_count=1,
            total_credit_amount=Decimal("5000"),
            total_debit_amount=Decimal("2000"),
            net_movement=Decimal("5000"),
        )

def test_currency_analytics_rejects_incorrect_transaction_counts():
    with pytest.raises(ValueError, match="credit_count"):
        CurrencyAnalytics(
            currency="NGN",
            total_transaction_count=3,
            credit_count=1,
            debit_count=1,
            total_credit_amount=Decimal("5000"),
            total_debit_amount=Decimal("2000"),
            net_movement=Decimal("3000"),
        )

def test_status_breakdown_normalizes_status():
    breakdown = TransactionStatusBreakdown(
        status=" successful ",
        transaction_count=2,
        credit_amount=Decimal("5000"),
        debit_amount=Decimal("0"),
    )

    assert breakdown.status == "SUCCESSFUL"

def test_financial_summary():
    summary = FinancialSummary(
        account_id=uuid4(),
        period=AnalyticsPeriod(
            start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        ),
        total_transaction_count=2,
        currencies=[
            CurrencyAnalytics(
                currency="NGN",
                total_transaction_count=2,
                credit_count=1,
                debit_count=1,
                total_credit_amount=Decimal("5000"),
                total_debit_amount=Decimal("2000"),
                net_movement=Decimal("3000"),
            )
        ],
        status_breakdown=[
            TransactionStatusBreakdown(
                status="SUCCESSFUL",
                transaction_count=2,
                credit_amount=Decimal("5000"),
                debit_amount=Decimal("2000"),
            )
        ],
    )

    assert summary.total_transaction_count == 2
    assert len(summary.currencies) == 1


def test_financial_summary_rejects_duplicate_currencies():
    currency = CurrencyAnalytics(
        currency="NGN",
        total_transaction_count=1,
        credit_count=1,
        debit_count=0,
        total_credit_amount=Decimal("100"),
        total_debit_amount=Decimal("0"),
        net_movement=Decimal("100"),
    )

    with pytest.raises(ValueError, match="duplicate currencies"):
        FinancialSummary(
            account_id=uuid4(),
            period=AnalyticsPeriod(
                start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
                end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
            ),
            total_transaction_count=2,
            currencies=[currency, currency],
            status_breakdown=[
                TransactionStatusBreakdown(
                    status="SUCCESSFUL",
                    transaction_count=2,
                    credit_amount=Decimal("200"),
                    debit_amount=Decimal("0"),
                )
            ],
        )


def test_empty_financial_summary_is_valid():
    summary = FinancialSummary(
        account_id=uuid4(),
        period=AnalyticsPeriod(
            start_at=datetime(2026, 11, 1, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        ),
        total_transaction_count=0,
    )

    assert summary.total_transaction_count == 0
    assert summary.currencies == []
    assert summary.status_breakdown == []
    