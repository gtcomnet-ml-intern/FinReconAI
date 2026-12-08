from decimal import Decimal
from uuid import UUID

from app.modules.analytics.schemas.analytics import FinancialSummary
from app.modules.analytics.schemas.comparison import (
    CurrencyPeriodComparison,
    FinancialPeriodComparison,
    MetricComparison,
    StatusPeriodComparison,
)

ZERO = Decimal("0")

class FinancialPeriodComparisonService:
    """
    Compares two financial summaries belonging to the same account.

    This service performs deterministic calculations only.
    It does not query the database or modify financial records.
    """

    def compare(
        self,
        *,
        previous: FinancialSummary,
        current: FinancialSummary,
    ) -> FinancialPeriodComparison:

        if previous.account_id != current.account_id:
            raise ValueError(
                "Cannot compare summaries belonging to different accounts"
            )

        previous_currencies = {
            item.currency: item for item in previous.currencies
        }
        current_currencies = {
            item.currency: item for item in current.currencies
        }

        currency_codes = sorted(
            set(previous_currencies) | set(current_currencies)
        )

        currency_comparisons = []

        for currency in currency_codes:
            previous_data = previous_currencies.get(currency)
            current_data = current_currencies.get(currency)

            currency_comparisons.append(
                CurrencyPeriodComparison(
                    currency=currency,
                    transaction_count=self._compare_metric(
                        previous_data.total_transaction_count
                        if previous_data else 0,
                        current_data.total_transaction_count
                        if current_data else 0,
                    ),
                    credit_count=self._compare_metric(
                        previous_data.credit_count if previous_data else 0,
                        current_data.credit_count if current_data else 0,
                    ),
                    debit_count=self._compare_metric(
                        previous_data.debit_count if previous_data else 0,
                        current_data.debit_count if current_data else 0,
                    ),
                    total_credit_amount=self._compare_metric(
                        previous_data.total_credit_amount
                        if previous_data else ZERO,
                        current_data.total_credit_amount
                        if current_data else ZERO,
                    ),
                    total_debit_amount=self._compare_metric(
                        previous_data.total_debit_amount
                        if previous_data else ZERO,
                        current_data.total_debit_amount
                        if current_data else ZERO,
                    ),
                    net_movement=self._compare_metric(
                        previous_data.net_movement
                        if previous_data else ZERO,
                        current_data.net_movement
                        if current_data else ZERO,
                    ),
                )
            )

        previous_statuses = {
            item.status: item for item in previous.status_breakdown
        }
        current_statuses = {
            item.status: item for item in current.status_breakdown
        }

        status_names = sorted(
            set(previous_statuses) | set(current_statuses)
        )

        status_comparisons = [
            StatusPeriodComparison(
                status=status,
                transaction_count=self._compare_metric(
                    previous_statuses[status].transaction_count
                    if status in previous_statuses else 0,
                    current_statuses[status].transaction_count
                    if status in current_statuses else 0,
                ),
            )
            for status in status_names 
        ]

        return FinancialPeriodComparison(
            account_id=previous.account_id,
            previous_period=previous.period,
            current_period=current.period,
            transaction_count=self._compare_metric(
                previous.total_transaction_count,
                current.total_transaction_count,
            ),
            currencies=currency_comparisons,
            statuses=status_comparisons,
        )

    @staticmethod
    def _compare_metric(
        previous_value: Decimal | int,
        current_value: Decimal | int,
    ) -> MetricComparison:

        previous_decimal = Decimal(previous_value)
        current_decimal = Decimal(current_value)

        absolute_change = current_decimal - previous_decimal

        percentage_change = (
            (absolute_change / previous_decimal) * Decimal("100")
            if previous_decimal != ZERO
            else None 
        )

        return MetricComparison(
            previous_value=previous_decimal,
            current_value=current_decimal,
            absolute_change=absolute_change,
            percentage_change=percentage_change,
        )