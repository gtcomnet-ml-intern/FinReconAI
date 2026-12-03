from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationFinding,
)

class TransactionDuplicateDetectionService:
    """
    Identifies potential duplicate transactions within one dataset.

    A duplicate candidate is defined by an identical normalized
    reference, amount, currency, and transaction type.

    This service only reports candidates. It never modifies records
    or claims that a transaction is definitively fraudulent or duplicated.
    """

    def detect(
        self,
        *,
        account_id: UUID,
        transactions: list[Transaction],
        dataset_name: str = "source",
    ) -> list[ReconciliationFinding]:
        self._validate_account(
            account_id=account_id,
            transactions=transactions,
            dataset_name=dataset_name,
        )
        self._validate_unique_ids(
            transactions=transactions,
            dataset_name=dataset_name,
        )

        groups: dict[tuple[str, Decimal, str, str], list[Transaction]] = (
            defaultdict(list) 
        )

        for transaction in transactions:
            reference = self._normalize_reference(transaction.reference)

            # An empty reference is not reliable enough for duplicate
            # fingerprinting. The matching engine reports invalid references.
            if not reference:
                continue

            fingerprint = (
                reference,
                transaction.amount,
                transaction.currency.upper(),
                transaction.transaction_type.upper(),
            )

            groups[fingerprint].append(transaction)

        findings: list[ReconciliationFinding] = []

        for fingerprint, group in groups.items():
            if len(group) < 2:
                continue

            reference, amount, currency, transaction_type = fingerprint

            findings.append(
                ReconciliationFinding(
                    discrepancy_type=DiscrepancyType.DUPLICATE_CANDIDATE,
                    severity=FindingSeverity.WARNING,
                    description=(
                        f"{len(group)} transactions in the "
                        f"{dataset_name!r} dataset share the same "
                        "duplicate fingerprint. Manual review is required." 
                    ),
                    transaction_ids=[
                        transaction.id for transaction in group 
                    ],
                    evidence={
                        "dataset": dataset_name,
                        "reference": reference,
                        "amount": amount,
                        "currency": currency,
                        "transaction_type": transaction_type,
                        "candidate_count": len(group),
                    },
                )
            )

        return findings

    @staticmethod
    def _normalize_reference(reference: str) -> str:
        return reference.strip().casefold()

    @staticmethod
    def _validate_account(
        *,
        account_id: UUID,
        transactions: list[Transaction],
        dataset_name: str,
    ) -> None:
        for transaction in transactions:
            if transaction.account_id != account_id:
                raise ValueError(
                    f"Transaction {transaction.id} in {dataset_name!r} "
                    "belongs to a different account."
                )

    @staticmethod
    def _validate_unique_ids(
        *,
        transactions: list[Transaction],
        dataset_name: str,
    ) -> None:
        transaction_ids = [transaction.id for transaction in transactions]

        if len(transaction_ids) != len(set(transaction_ids)):
            raise ValueError(
                f"The {dataset_name!r} dataset contains duplicate "
                "transaction IDs."
            )