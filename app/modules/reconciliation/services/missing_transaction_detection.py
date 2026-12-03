from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationFinding,
)

class TransactionMissingDetectionService:
    """Detect transactions present in one dataset but absent from another."""

    def detect(
        self,
        *,
        account_id: UUID,
        source_transactions: list[Transaction],
        comparison_transactions: list[Transaction],
        source_name: str = "source",
        comparison_name: str = "comparison",
    ) -> list[ReconciliationFinding]:
        self._validate_dataset(
            account_id=account_id,
            transactions=source_transactions,
            dataset_name=source_name,
        )
        self._validate_dataset(
            account_id=account_id,
            transactions=comparison_transactions,
            dataset_name=comparison_name,
        )

        source_by_reference = self._group_by_reference(source_transactions)
        comparison_by_reference = self._group_by_reference(
            comparison_transactions 
        )

        findings: list[ReconciliationFinding] = []

        all_references = (
            set(source_by_reference) | set(comparison_by_reference)
        )

        for reference in sorted(all_references):
            source_group = source_by_reference.get(reference, [])
            comparison_group = comparison_by_reference.get(reference, [])

            # A reference appearing on both sides is not missing.
            if source_group and comparison_group:
                continue

            # Do not infer missing transactions from ambiguous references.
            if len(source_group) > 1 or len(comparison_group) > 1:
                continue

            if len(source_group) == 1:
                transaction = source_group[0]
                findings.append(
                    self._build_finding(
                        discrepancy_type=(
                            DiscrepancyType.MISSING_IN_COMPARISON
                        ),
                        description=(
                            f"Transaction with reference '{reference}' "
                            f"exists in {source_name} but not in "
                            f"{comparison_name}."
                        ),
                        transaction=transaction,
                        dataset_name=source_name,
                        missing_dataset_name=comparison_name,
                    )
                )

            elif len(comparison_group) == 1:
                transaction = comparison_group[0]
                findings.append(
                    self._build_finding(
                        discrepancy_type=DiscrepancyType.MISSING_IN_SOURCE,
                        description=(
                            f"Transaction with reference '{reference}' "
                            f"exists in {comparison_name} but not in "
                            f"{source_name}."
                        ),
                        transaction=transaction,
                        dataset_name=comparison_name,
                        missing_dataset_name=source_name,
                    )
                )

        return findings

    @staticmethod
    def _group_by_reference(
        transactions: list[Transaction],
    ) -> dict[str, list[Transaction]]:
        grouped: dict[str. list[Transaction]] = defaultdict(list)

        for transaction in transactions:
            reference = transaction.reference.strip().casefold()

            # Blank references cannot reliably identify a transaction.
            if not reference:
                continue

            grouped[reference].append(transaction)

        return grouped

    @staticmethod
    def _validate_dataset(
        *,
        account_id: UUID,
        transactions: list[Transaction],
        dataset_name: str,
    ) -> None:
        seen_ids: set[UUID] = set()

        for transaction in transactions:
            if transaction.account_id != account_id:
                raise ValueError(
                    f"Transaction in {dataset_name} dataset belongs "
                    "to a different account."
                )

            if transaction.id in seen_ids:
                raise ValueError(
                    f"Duplicate transaction ID found in "
                    f"{dataset_name} dataset: {transaction.id}"
                )

            seen_ids.add(transaction.id)

    @staticmethod
    def _build_finding(
        *,
        discrepancy_type: DiscrepancyType,
        description: str,
        transaction: Transaction,
        dataset_name: str,
        missing_dataset_name: str,
    ) -> ReconciliationFinding:
        return ReconciliationFinding(
            discrepancy_type=discrepancy_type,
            severity=FindingSeverity.WARNING,
            description=description,
            transaction_ids=[transaction.id],
            evidence={
                "reference": transaction.reference,
                "amount": transaction.amount,
                "currency": transaction.currency,
                "transaction_type": transaction.transaction_type,
                "present_in": dataset_name,
                "missing_from": missing_dataset_name,
            },
        )