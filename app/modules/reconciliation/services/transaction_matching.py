# from __future__ import annotations

# from collections import defaultdict
# from datetime import datetime, timezone
# from uuid import UUID

# from app.modules.financial_data.schemas.transaction import Transaction
# from app.modules.reconciliation.enums import (
#     DiscrepancyType,
#     FindingSeverity,
#     ReconciliationMatchStatus,
#     ReconciliationRunStatus,
# )
# from  app.modules.reconciliation.schemas.reconciliation import (
#     ReconciliationFinding,
#     ReconciliationMatch,
#     ReconciliationResult,
#     ReconciliationSummary,
# )

# class TransactionMatchingService:
#     """
#     Deterministically matches transactions between two datasets.

#     Matching is based on normalized transaction references.
#     A reference is only considered matchable when it identifies 
#     exactly one transaction in each dataset.
#     """

#     def match(
#         self,
#         *,
#         account_id: UUID,
#         source_transactions: list[Transaction],
#         comparison_transactions: list[Transaction],
#         source_name: str = "source",
#         comparison_name: str = "comparison",
#     ) -> ReconciliationResult:
#         started_at = datetime.now(timezone.utc)

#         self._validate_dataset_account(
#             transactions=source_transactions,
#             expected_account_id=account_id,
#             dataset_name=comparison_name,
#         )
#         self._validate_dataset_account(
#             transactions=comparison_transactions,
#             expected_account_id=account_id,
#             dataset_name=comparison_name,
#         )
#         self._validate_unique_ids(source_transactions, source_name)
#         self._validate_unique_ids(comparison_transactions, comparison_name)

#         source_groups = self._group_by_reference(source_transactions)
#         comparison_groups = self._group_by_reference(comparison_transactions)

#         matches: list[ReconciliationMatch] = []
#         findings: list[ReconciliationFinding] = []

#         all_references = set(source_groups) | set(comparison_groups)

#         for reference in sorted(all_references):
#             source_group = source_groups.get(reference, [])
#             comparison_group = comparison_groups.get(reference, [])

#             # Blank references cannot safely identify a transaction.
#             if not reference:
#                 findings.append(
#                     self._finding(
#                         discrepancy_type=DiscrepancyType.INVALID_REFERENCE,
#                         description=(
#                             "One or more transactions have an empty "
#                             "or whitespace-only reference."
#                         ),
#                         source_ids=[tx.id for tx in source_group],
#                         comparison_ids=[tx.id for tx in comparison_group],
#                         evidence={
#                             "source_count": len(source_group),
#                             "comparison_count": len(comparison_group),
#                         },
#                     )
#                 )
#                 continue

#             # A reference must identify exactly one transaction on each side.
#             if len(source_group) > 1 or len(comparison_group) > 1:
#                 findings.append(
#                     self._finding(
#                         discrepancy_type=DiscrepancyType.AMBIGUOUS_REFERENCE,
#                         description=(
#                             "The transaction reference is not unique "
#                             "across the supplied datasets. Automatic "
#                             "matching was skipped."
#                         ),
#                         source_ids=[tx.id for tx in source_group],
#                         comparison_ids=[tx.id for tx in comparison_group],
#                         evidence={
#                             "reference": reference,
#                             "source_count": len(source_group),
#                             "comparison_count": len(comparison_group),
#                         },
#                     )
#                 )
#                 continue 

#             # A source transaction has no corresponding comparison record.
#             if len(source_group) == 1 and not comparison_group:
#                 transaction = source_group[0]
#                 findings.append(
#                     self._finding(
#                         discrepancy_type=DiscrepancyType.MISSING_IN_COMPARISON,
#                         description=(
#                             "A source transaction has no matching "
#                             "transaction in the comparison dataset."
#                         ),
#                         source_ids=[transaction.id],
#                         evidence={"reference": reference},
#                     )
#                 )
#                 continue

#             # A comparison transaction has no corresponding source record.
#             if len(comparison_group) == 1 and not source_group:
#                 transaction = comparison_group[0]
#                 findings.append(
#                     self._finding(
#                         discrepancy_type=DiscrepancyType.MISSING_IN_SOURCE,
#                         description=(
#                             "A comparison transaction has no matching "
#                             "transaction in the source dataset."
#                         ),
#                         comparison_ids=[transaction.id],
#                         evidence={"reference": reference},
#                     )
#                 )
#                 continue

#             # Exactly one transaction exists on each side
#             source_transaction = source_group[0]
#             comparison_transaction = comparison_group[0]

#             discrepancies = self._compare_transactions(
#                 source_transaction,
#                 comparison_transaction,
#             )

#             matches.append(
#                 ReconciliationMatch(
#                     source_transaction_id=source_transaction.id,
#                     comparison_transaction_id=comparison_transaction.id,
#                     status=(
#                         ReconciliationMatchStatus.DISCREPANCY
#                         if discrepancies
#                         else ReconciliationMatchStatus.MATCHED
#                     ),
#                     discrepancies=discrepancies,
#                 )
#             )

#             if discrepancies:
#                 findings.append(
#                     self._finding(
#                         discrepancy_type=discrepancies[0],
#                         description=(
#                             "Transactions share a reference but differ "
#                             "in one or more financial attributes."
#                         ),
#                         source_ids=[source_transaction.id],
#                         comparison_ids=[comparison_transaction.id],
#                         evidence={
#                             "reference": reference,
#                             "discrepancies": ",".join(
#                                 item.value for item in discrepancies
#                             ),
#                         },
#                     )
#                 )

#         completed_at = datetime.now(timezone.utc)

#         discrepancy_match_count = sum(
#             1 for match in matches if match.discrepancies 
#         )

#         summary = ReconciliationSummary(
#             source_transaction_count=len(source_transactions),
#             comparison_transaction_count=len(comparison_transactions),
#             matched_count=sum(
#                 1 for match in matches if not  match.discrepancies 
#             ),
#             unmatched_source_count=sum(
#                 1
#                 for finding in findings
#                 if finding.discrepancy_type
#                 == DiscrepancyType.MISSING_IN_COMPARISON 
#             ),
#             unmatched_comparison_count=sum(
#                 1
#                 for finding in findings
#                 if finding.discrepancy_type
#                 == DiscrepancyType.MISSING_IN_SOURCE 
#             ),
#             duplicate_candidate_count=0,
#             discrepancy_count=len(findings),
#         )

#         return ReconciliationResult(
#             account_id=account_id,
#             source_name=source_name,
#             comparison_name=comparison_name,
#             status=ReconciliationRunStatus.COMPLETED,
#             started_at=started_at,
#             completed_at=completed_at,
#             summary=summary,
#             matches=matches,
#             findings=findings,
#         )

#     @staticmethod
#     def _normalize_reference(reference: str) -> str:
#         return reference.strip().casefold()

#     def _group_by_reference(
#         self,
#         transactions: list[Transaction],
#     ) -> dict[str, list[Transaction]]:
#         groups: dict[str, list[Transaction]] = defaultdict(list)

#         for transaction in transactions:
#             reference = self._normalize_reference(transaction.reference)
#             groups[reference].append(transaction)

#         return dict(groups)

#     @staticmethod
#     def _compare_transactions(
#         source: Transaction,
#         comparison: Transaction,
#     ) -> list[DiscrepancyType]:
#         discrepancies: list[DiscrepancyType] = []

#         if source.amount != comparison.amount:
#             discrepancies.append(DiscrepancyType.AMOUNT_MISMATCH)

#         if source.currency.upper() != comparison.currency.upper():
#             discrepancies.append(DiscrepancyType.CURRENCY_MISMATCH)

#         if source.transaction_type.upper() !=  comparison.transaction_type.upper():
#             discrepancies.append(DiscrepancyType.TRANSACTION_TYPE_MISMATCH)

#         if source.status.upper() != comparison.status.upper():
#             discrepancies.append(DiscrepancyType.STATUS_MISMATCH)

#         return discrepancies

#     @staticmethod
#     def _validate_dataset_account(
#         *,
#         transactions: list[Transaction],
#         expected_account_id: UUID,
#         dataset_name: str,
#     ) -> None:
#         for transaction in transactions:
#             if transaction.account_id != expected_account_id:
#                 raise ValueError(
#                     f"Transaction {transaction.id} in {dataset_name!r} "
#                     "belongs to a different account."
#                 )

#     @staticmethod
#     def _validate_unique_ids(
#         transactions: list[Transaction],
#         dataset_name: str,
#     ) -> None:
#         ids = [transaction.id for transaction in transactions]

#         if len(ids) != len(set(ids)):
#             raise ValueError(
#                 f"The {dataset_name!r} dataset contains duplicate "
#                 "transaction IDs."
#             )

#     @staticmethod
#     def _finding(
#         *,
#         discrepancy_type: DiscrepancyType,
#         description: str,
#         source_ids: list[UUID] | None = None,
#         comparison_ids: list[UUID] | None = None,
#         evidence: dict | None = None,
#     ) -> ReconciliationFinding:
#         return ReconciliationFinding(
#             discrepancy_type=discrepancy_type,
#             severity=FindingSeverity.WARNING,
#             description=description,
#             source_transaction_ids=source_ids or [],
#             comparison_transaction_ids=comparison_ids or [],
#             evidence=evidence or {}
#         )

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from uuid import UUID

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
    ReconciliationMatchStatus,
    ReconciliationRunStatus,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationFinding,
    ReconciliationMatch,
    ReconciliationResult,
    ReconciliationSummary,
)
from app.modules.reconciliation.services.discrepancy_detection import (
    TransactionDiscrepancyDetectionService,
)

class TransactionMatchingService:
    """
    Deterministically matches transactions between two datasets.

    Matching is based on normalized transaction references

    A reference is considered matchable only when it identifies
    exactly one transaction in each dataset.

    Attribute comparison is delegated to the dedicated
    TransactionDiscrepancyDetectionService.
    """

    def __init__(
        self,
        discrepancy_detector: TransactionDiscrepancyDetectionService | None = None,
    ) -> None:
        self.discrepancy_detector = (
            discrepancy_detector
            or TransactionDiscrepancyDetectionService()
        )

    def match(
        self,
        *,
        account_id: UUID,
        source_transactions: list[Transaction],
        comparison_transactions: list[Transaction],
        source_name: str = "source",
        comparison_name: str = "comparison",
    ) -> ReconciliationResult:

        started_at = datetime.now(timezone.utc)

        # Validate account ownership for both datasets.
        self._validate_dataset_account(
            transactions=source_transactions,
            expected_account_id=account_id,
            dataset_name=source_name,
        )

        self._validate_dataset_account(
            transactions=comparison_transactions,
            expected_account_id=account_id,
            dataset_name=comparison_name,
        )

        # Ensure transaction IDs are unique within each dataset
        self._validate_unique_ids(
            source_transactions,
            source_name,
        )

        self._validate_unique_ids(
            comparison_transactions,
            comparison_name,
        )

        # Group transactions by normalized reference
        source_groups = self._group_by_reference(source_transactions)
        comparison_groups = self._group_by_reference(
            comparison_transactions
        )

        matches: list[ReconciliationMatch] = []
        findings: list[ReconciliationFinding] = []

        all_references = set(source_groups) | set(comparison_groups)

        for reference in sorted(all_references):
            source_group = source_groups.get(reference, [])
            comparison_group = comparison_groups.get(reference, [])

            # Empty references cannot reliably identify tranasctions.
            if not reference:
                findings.append(
                    self._finding(
                        discrepancy_type=DiscrepancyType.INVALID_REFERENCE,
                        description=(
                            "One or more transactions have an empty "
                            "or whitespace-only reference."
                        ),
                        source_ids=[
                            transaction.id
                            for transaction in source_group
                        ],
                        comparison_ids=[
                            transaction.id
                            for transaction in comparison_group 
                        ],
                        evidence={
                            "source_count": len(source_group),
                            "comparison_count": len(comparison_group),
                        },
                    )
                )
                continue

            # Never arbitrarily match duplicate references.
            if len(source_group) > 1 or len(comparison_group) > 1:
                findings.append(
                    self._finding(
                        discrepancy_type=(
                            DiscrepancyType.AMBIGUOUS_REFERENCE
                        ),
                        description=(
                            "The transaction reference is not unique "
                            "across the supplied datasets. Automatic "
                            "matching was skipped."
                        ),
                        source_ids=[
                            transaction.id
                            for transaction in source_group
                        ],
                        comparison_ids=[
                            transaction.id
                            for transaction in comparison_group
                        ],
                        evidence={
                            "reference": reference,
                            "source_count": len(source_group),
                            "comparison_count": len(comparison_group),
                        },
                    )
                )
                continue

            # Transmission exists only in the source dataset.
            if len(source_group) == 1 and not comparison_group:
                transaction = source_group[0]

                findings.append(
                    self._finding(
                        discrepancy_type=(
                            DiscrepancyType.MISSING_IN_COMPARISON
                        ),
                        description=(
                            "A source transaction has no matching "
                            "transaction in the comparison dataset."
                        ),
                        source_ids=[transaction.id],
                        evidence={
                            "reference": reference,
                        },
                    )
                )
                continue

            # Transaction exists only in the comparison dataset.
            if len(comparison_group) == 1 and not source_group:
                transaction = comparison_group[0]

                findings.append(
                    self._finding(
                        discrepancy_type=DiscrepancyType.MISSING_IN_SOURCE,
                        description=(
                            "A comparison transaction has no matching "
                            "transaction in the source dataset."
                        ),
                        comparison_ids=[transaction.id],
                        evidence={
                            "reference": reference,
                        },
                    )
                )
                continue

            # Exactly one transaction exists in each dataset.
            source_transaction = source_group[0]
            comparison_transaction = comparison_group[0]

            # Delegate financial attribute comparison.
            discrepancy_findings = self.discrepancy_detector.detect(
                source_transaction=source_transaction,
                comparison_transaction=comparison_transaction,
            )

            discrepancies = [
                finding.discrepancy_type
                for finding in discrepancy_findings
            ]

            # Record the matched pair.
            matches.append(
                ReconciliationMatch(
                    source_transaction_id=source_transaction.id,
                    comparison_transaction_id=comparison_transaction.id,
                    status=(
                        ReconciliationMatchStatus.DISCREPANCY
                        if discrepancies
                        else ReconciliationMatchStatus.MATCHED
                    ),
                    discrepancies=discrepancies,
                )
            )

            # Preserve every individual discrepancy finding.
            findings.extend(discrepancy_findings)

        completed_at = datetime.now(timezone.utc)

        # Calculate reconciliation summary.
        summary = ReconciliationSummary(
            source_transaction_count=len(source_transactions),
            comparison_transaction_count=len(comparison_transactions),
            matched_count=sum(
                1
                for match in matches
                if match.status == ReconciliationMatchStatus.MATCHED 
            ),
            unmatched_source_count=sum(
                1
                for finding in findings
                if finding.discrepancy_type
                == DiscrepancyType.MISSING_IN_COMPARISON
            ),
            unmatched_comparison_count=sum(
                1
                for finding in findings
                if finding.discrepancy_type
                == DiscrepancyType.MISSING_IN_SOURCE 
            ),
            duplicate_candidate_count=0,
            discrepancy_count=len(findings),
        )

        return ReconciliationResult(
            account_id=account_id,
            source_name=source_name,
            comparison_name=comparison_name,
            status=ReconciliationRunStatus.COMPLETED,
            started_at=started_at,
            completed_at=completed_at,
            summary=summary,
            matches=matches,
            findings=findings,
        )

    @staticmethod
    def _normalize_reference(reference: str) -> str:
        return reference.strip().casefold()
    
    def _group_by_reference(
        self,
        transactions: list[Transaction],
    ) -> dict[str, list[Transaction]]:
        groups: dict[str, list[Transaction]] = defaultdict(list)

        for transaction in transactions:
            reference = self._normalize_reference(
                transaction.reference
            )
            groups[reference].append(transaction)

        return dict(groups)

    @staticmethod
    def _validate_dataset_account(
        *,
        transactions: list[Transaction],
        expected_account_id: UUID,
        dataset_name: str,
    ) -> None:
        for transaction in transactions:
            if transaction.account_id != expected_account_id:
                raise ValueError(
                    f"Transaction {transaction.id} in {dataset_name!r} "
                    "belongs to a different account."
                )

    @staticmethod
    def _validate_unique_ids(
        transactions: list[Transaction],
        dataset_name: str,
    ) -> None:
        ids = [transaction.id for transaction in transactions]

        if len(ids) != len(set(ids)):
            raise ValueError(
                f"The {dataset_name!r} dataset contains duplicate "
                "transaction IDs."
            )

    @staticmethod
    def _finding(
        *,
        discrepancy_type: DiscrepancyType,
        description: str,
        source_ids: list[UUID] | None = None,
        comparison_ids: list[UUID] | None = None,\
        evidence: dict | None = None,
    ) -> ReconciliationFinding:
        return ReconciliationFinding(
            discrepancy_type=discrepancy_type,
            severity=FindingSeverity.WARNING,
            description=description,
            source_transaction_ids=source_ids or [],
            comparison_transaction_ids=comparison_ids or [],
            evidence=evidence or {},
        )