from __future__ import annotations

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationFinding,
)

class TransactionDiscrepancyDetectionService:
    """
    Detects financial attribute differences between two transactions.

    The caller is responsible for supplying a candidate pair.
    This service does not perform transaction matching.
    """

    def detect(
        self,
        *,
        source_transaction: Transaction,
        comparison_transaction: Transaction,
    ) -> list[ReconciliationFinding]:
        self._validate_account_ownership(
            source_transaction=source_transaction,
            comparison_transaction=comparison_transaction,
        )

        discrepancies: list[ReconciliationFinding] = []

        if source_transaction.amount != comparison_transaction.amount:
            discrepancies.append(
                self._build_finding(
                    discrepancy_type=DiscrepancyType.AMOUNT_MISMATCH,
                    description="The transaction amounts differ.",
                    source_transaction=source_transaction,
                    comparison_transaction=comparison_transaction,
                    evidence={
                        "source_amount": source_transaction.amount,
                        "comparison_amount": comparison_transaction.amount,
                    },
                )
            )

        source_currency = source_transaction.currency.strip().upper()
        comparison_currency = (
            comparison_transaction.currency.strip().upper()
        )

        if source_currency != comparison_currency:
            discrepancies.append(
                self._build_finding(
                    discrepancy_type=DiscrepancyType.CURRENCY_MISMATCH,
                    description="The transaction currencies differ.",
                    source_transaction=source_transaction,
                    comparison_transaction=comparison_transaction,
                    evidence={
                        "source_currency": source_currency,
                        "comparison_currency": comparison_currency,
                    },
                )
            )

        source_type = source_transaction.transaction_type.strip().upper()
        comparison_type = (
            comparison_transaction.transaction_type.strip().upper() 
        )

        if source_type != comparison_type:
            discrepancies.append(
                self._build_finding(
                    discrepancy_type=(
                        DiscrepancyType.TRANSACTION_TYPE_MISMATCH
                    ),
                    description="The transaction types differ.",
                    source_transaction=source_transaction,
                    comparison_transaction=comparison_transaction,
                    evidence={
                        "source_transaction_type": source_type,
                        "comparison_transaction_type": comparison_type,
                    },
                )
            )

        source_status = source_transaction.status.strip().upper()
        comparison_status = comparison_transaction.status.strip().upper()


        if source_status != comparison_status:
            discrepancies.append(
                self._build_finding(
                    discrepancy_type=DiscrepancyType.STATUS_MISMATCH,
                    description="The transaction statues differ.",
                    source_transaction=source_transaction,
                    comparison_transaction=comparison_transaction,
                    evidence={
                        "source_status": source_status,
                        "comparison_status": comparison_status,
                    },
                )
            )

        return discrepancies

    @staticmethod
    def _validate_account_ownership(
        *,
        source_transaction: Transaction,
        comparison_transaction: Transaction,
    ) -> None:
        if source_transaction.account_id != comparison_transaction.account_id:
            raise ValueError(
                "Cannot compare transaction belonging to different accounts."
            )

    @staticmethod
    def _build_finding(
        *,
        discrepancy_type: DiscrepancyType,
        description: str,
        source_transaction: Transaction,
        comparison_transaction: Transaction,
        evidence: dict,
    ) -> ReconciliationFinding:
        return ReconciliationFinding(
            discrepancy_type=discrepancy_type,
            severity=FindingSeverity.WARNING,
            description=description,
            source_transaction_ids=[source_transaction.id],
            comparison_transaction_ids=[comparison_transaction.id],
            evidence=evidence,
        )