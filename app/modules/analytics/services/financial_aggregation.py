from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from typing import Iterable, Protocol
from uuid import UUID

from app.modules.analytics.schemas.analytics import (
    CurrencyAnalytics,
    FinancialSummary,
    TransactionStatusBreakdown,
)
from app.modules.analytics.schemas.period import AnalyticsPeriod

ZERO = Decimal("0")

class TransactionRecord(Protocol):
    id: UUID
    account_id: UUID
    amount: Decimal
    currency: str
    transaction_type: str
    status: str
    created_at: datetime


class FinancialAggregationAccumulator:
    """
    Maintains financial aggregation state incrementally.

    Transaction objects are processed individually and are not retained.
    Transaction IDs are retained to detect duplicates.
    """

    def __init__(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        track_duplicate_ids: bool = True,
    ) -> None:
        self.account_id = account_id
        self.period = period 
        self.track_duplicate_ids = track_duplicate_ids

        self.currency_totals = defaultdict(
            lambda: {
                "total_transaction_count": 0,
                "credit_count": 0,
                "debit_count": 0,
                "total_credit_amount": ZERO,
                "total_debit_amount": ZERO, 
            }
        )

        self.status_totals = defaultdict(
            lambda: {
                "transaction_count": 0,
                "credit_amount": ZERO,
                "debit_amount": ZERO,
            }
        )

        self.seen_transaction_ids: set[UUID] = set()
        self.total_transaction_count = 0

    def add(self, transaction: TransactionRecord) -> None:
        """
        Validate and incorporate one transaction into the accumulator.
        """

        self._validate_transaction(transaction)

        if not self._is_within_period(transaction.created_at):
            return 

        currency = transaction.currency.strip().upper()
        transaction_type = transaction.transaction_type.strip().upper()
        status = transaction.status.strip().upper()
        amount = transaction.amount

        currency_data = self.currency_totals[currency]
        status_data = self.status_totals[status]

        currency_data["total_transaction_count"] += 1
        status_data["transaction_count"] += 1
        self.total_transaction_count += 1

        if transaction_type == "CREDIT":
            currency_data["credit_count"] += 1
            currency_data["total_credit_amount"] += amount
            status_data["credit_amount"] += amount

        else:
            currency_data["debit_count"] += 1
            currency_data["total_debit_amount"] += amount
            status_data["debit_amount"] += amount

    def build(self) -> FinancialSummary:
        """
        Build an immutable financial summary from current state.
        """

        currencies = []

        for currency, totals in sorted(self.currency_totals.items()):
            total_credit = totals["total_credit_amount"]
            total_debit = totals["total_debit_amount"]

            currencies.append(
                CurrencyAnalytics(
                    currency=currency,
                    total_transaction_count=totals[
                        "total_transaction_count"
                    ],
                    credit_count=totals["credit_count"],
                    debit_count=totals["debit_count"],
                    total_credit_amount=total_credit,
                    total_debit_amount=total_debit,
                    net_movement=total_credit - total_debit,
                )
            )

        status_breakdown = [
            TransactionStatusBreakdown(
                status=status,
                transaction_count=totals["transaction_count"],
                credit_amount=totals["credit_amount"],
                debit_amount=totals["debit_amount"],
            )
            for status, totals, in sorted(self.status_totals.items())
        ]

        return FinancialSummary(
            account_id=self.account_id,
            period=self.period,
            total_transaction_count=self.total_transaction_count,
            currencies=currencies,
            status_breakdown=status_breakdown,
        )

    def _is_within_period(self, created_at: datetime) -> bool:
        return self.period.start_at <= created_at < self.period.end_at

    def _validate_transaction(
        self,
        transaction: TransactionRecord,
    ) -> None:

        if transaction.account_id != self.account_id:
            raise ValueError(
                "Transaction does not belong to the requested account"
            )

        if self.track_duplicate_ids:
            if transaction.id in self.seen_transaction_ids:
                raise ValueError(
                    f"Duplicate transaction ID detected: {transaction.id}"
                )

            self.seen_transaction_ids.add(transaction.id)

        if (
            transaction.created_at.tzinfo is None
            or transaction.created_at.utcoffset() is None 
        ):
            raise ValueError(
                "Transaction created_at must be timezone-aware"
            )

        if not transaction.amount.is_finite():
            raise ValueError("Transaction amount must be finite")

        if transaction.amount <= ZERO:
            raise ValueError(
                "Transaction amount must be greater than zero"
            )

        if (
            not transaction.currency
            or len(transaction.currency.strip()) != 3
        ):
            raise ValueError(
                "Transaction currency must contain exactly three characters"
            )

        if transaction.transaction_type.strip().upper() not in {
            "CREDIT",
            "DEBIT",
        }:
            raise ValueError(
                "Transaction type must be CREDIT or DEBIT"
            )

        if not transaction.status.strip():
            raise ValueError("Transaction status cannot be empty")


class FinancialAggregationService:
    """
    Aggregate financial transactions into an account summary.

    Supports both iterable aggregation and incremental processing.
    """

    def create_accumulator(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
    ) -> FinancialAggregationAccumulator:
        return FinancialAggregationAccumulator(
            account_id=account_id,
            period=period,
        )

    def aggregate(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        transactions: Iterable[TransactionRecord],
    ) -> FinancialSummary:

        accumulator = self.create_accumulator(
            account_id=account_id,
            period=period,
        )

        for transaction in transactions:
            accumulator.add(transaction)

        return accumulator.build()

# class FinancialAggregationService:
#     """
#     Aggregates persisted financial transactions into an account summary.

#     This service performs calculations only. It does not query the database,
#     commit transactions, or modify transaction records.
#     """

#     def aggregate(
#         self,
#         *,
#         account_id: UUID,
#         period: AnalyticsPeriod,
#         transactions: Iterable[TransactionRecord],
#     ) -> FinancialSummary:

#         currency_totals = defaultdict(
#             lambda: {
#                 "total_transaction_count": 0,
#                 "credit_count": 0,
#                 "debit_count": 0,
#                 "total_credit_amount": ZERO,
#                 "total_debit_amount": ZERO, 
#             }
#         )

#         status_totals = defaultdict(
#             lambda: {
#                 "transaction_count": 0,
#                 "credit_amount": ZERO,
#                 "debit_amount": ZERO, 
#             }
#         )

#         seen_transactions_ids: set[UUID] = set()
#         total_transaction_count = 0

#         for transaction in transactions:
#             self._validate_transaction(
#                 transaction=transaction,
#                 account_id=account_id,
#                 seen_transaction_ids=seen_transactions_ids,
#             )

#             if not self._is_within_period(
#                 transaction.created_at,
#                 period,
#             ):
#                 continue

#             currency = transaction.currency.strip().upper()
#             transaction_type = transaction.transaction_type.strip().upper()
#             status = transaction.status.strip().upper()
#             amount = transaction.amount

#             currency_data = currency_totals[currency]
#             status_data = status_totals[status]

#             currency_data["total_transaction_count"] += 1
#             status_data["transaction_count"] += 1
#             total_transaction_count += 1

#             if transaction_type == "CREDIT":
#                 currency_data["credit_count"] += 1
#                 currency_data["total_credit_amount"] += amount
#                 status_data["credit_amount"] += amount

#             else:
#                 currency_data["debit_count"] += 1
#                 currency_data["total_debit_amount"] += amount
#                 status_data["debit_amount"] += amount

#         currencies = []

#         for currency, totals in sorted(currency_totals.items()):
#             total_credit = totals["total_credit_amount"]
#             total_debit = totals["total_debit_amount"]

#             currencies.append(
#                 CurrencyAnalytics(
#                     currency=currency,
#                     total_transaction_count=totals[
#                         "total_transaction_count"
#                     ],
#                     credit_count=totals["credit_count"],
#                     debit_count=totals["debit_count"],
#                     total_credit_amount=total_credit,
#                     total_debit_amount=total_debit,
#                     net_movement=total_credit - total_debit,
#                 )
#             )

#         status_breakdown = [
#             TransactionStatusBreakdown(
#                 status=status,
#                 transaction_count=totals["transaction_count"],
#                 credit_amount=totals["credit_amount"],
#                 debit_amount=totals["debit_amount"],
#             )
#             for status, totals in sorted(status_totals.items())
#         ]

#         return FinancialSummary(
#             account_id=account_id,
#             period=period,
#             total_transaction_count=total_transaction_count,
#             currencies=currencies,
#             status_breakdown=status_breakdown,
#         )

#     @staticmethod
#     def _is_within_period(
#         created_at: datetime,
#         period: AnalyticsPeriod,
#     ) -> bool:
#         return period.start_at <= created_at < period.end_at

#     @staticmethod
#     def _validate_transaction(
#         *,
#         transaction: TransactionRecord,
#         account_id: UUID,
#         seen_transaction_ids: set[UUID],
#     ) -> None:

#         if transaction.account_id != account_id:
#             raise ValueError(
#                 "Transaction does not belong to the requested account"
#             )

#         if transaction.id in seen_transaction_ids:
#             raise ValueError(
#                 f"Duplicate transaction ID detected: {transaction.id}"
#             )

#         seen_transaction_ids.add(transaction.id)

#         if (
#             transaction.created_at.tzinfo is None
#             or transaction.created_at.utcoffset() is None 
#         ):
#             raise ValueError(
#                 "Transaction created_at must be timezone-aware"
#             )

#         if transaction.amount <= ZERO:
#             raise ValueError(
#                 "Transaction amount must be greater than zero"
#             )

#         if not transaction.currency or len(transaction.currency.strip()) != 3:
#             raise ValueError(
#                 "Transaction currency must contain exactly three characters"
#             )

#         if transaction.transaction_type.strip().upper() not in {
#             "CREDIT",
#             "DEBIT",
#         }:
#             raise ValueError(
#                 "Transaction type must be CREDIT or DEBIT"
#             )

#         if not transaction.status.strip():
#             raise ValueError("Transaction status cannot be empty")