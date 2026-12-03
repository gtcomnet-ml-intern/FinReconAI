from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    ReconciliationMatchStatus,
    ReconciliationRunStatus,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationResult,
    ReconciliationSummary,
)
from app.modules.reconciliation.services.duplicate_detection import (
    TransactionDuplicateDetectionService,
)
from app.modules.reconciliation.services.missing_transaction_detection import (
    TransactionMissingDetectionService,
)
from app.modules.reconciliation.services.transaction_matching import (
    TransactionMatchingService,
)

class ReconciliationOrchestrator:
    """Coordinates all transaction reconciliation detection services."""

    def __init__(
        self,
        *,
        matching_service: TransactionMatchingService,
        duplicate_detector: TransactionDuplicateDetectionService,
        missing_detector: TransactionMissingDetectionService,
    ) -> None:
        self.matching_service = matching_service
        self.duplicate_detector = duplicate_detector
        self.missing_detector = missing_detector

    def reconcile(
        self,
        *,
        account_id: UUID,
        source_transactions: list[Transaction],
        comparison_transactions: list[Transaction],
        source_name: str = "source",
        comparison_name: str = "comparison",
    ) -> ReconciliationResult:
        started_at = datetime.now(timezone.utc)

        # 1. Match transactions and detect discrepancies between matched pairs.
        matching_result = self.matching_service.match(
            account_id=account_id,
            source_transactions=source_transactions,
            comparison_transactions=comparison_transactions,
            source_name=source_name,
            comparison_name=comparison_name,
        )

        # The matching service currently also reports missing transactions.
        # The dedicated missing detector below owns those findings instead.
        findings = [
            finding
            for finding in matching_result.findings
            if finding.discrepancy_type not in {
                DiscrepancyType.MISSING_IN_SOURCE,
                DiscrepancyType.MISSING_IN_COMPARISON,
            }
        ]

        # 2. Detect duplicates independently within each dataset.
        findings.extend(
            self.duplicate_detector.detect(
                account_id=account_id,
                transactions=source_transactions,
                dataset_name=source_name,
            )
        )

        findings.extend(
            self.duplicate_detector.detect(
                account_id=account_id,
                transactions=comparison_transactions,
                dataset_name=comparison_name,
            )
        )

        # 3. Detect transactions missing from either dataset.
        findings.extend(
            self.missing_detector.detect(
                account_id=account_id,
                source_transactions=source_transactions,
                comparison_transactions=comparison_transactions,
                source_name=source_name,
                comparison_name=comparison_name,
            )
        )

        # 4. Calculate the final summary .
        unmatched_source_count = sum(
            finding.discrepancy_type
            == DiscrepancyType.MISSING_IN_COMPARISON
            for finding in findings
        )

        unmatched_comparison_count = sum(
            finding.discrepancy_type
            == DiscrepancyType.MISSING_IN_SOURCE
            for finding in findings
        )

        duplicate_candidate_count = sum(
            finding.discrepancy_type
            == DiscrepancyType.DUPLICATE_CANDIDATE
            for finding in findings 
        )

        discrepancy_count = sum(
            finding.discrepancy_type
            != DiscrepancyType.DUPLICATE_CANDIDATE
            for finding in findings 
        )

        summary = ReconciliationSummary(
            source_transaction_count=len(source_transactions),
            comparison_transaction_count=len(comparison_transactions),
            # A matched pair counts even if its attributes have discrepancies.
            matched_count=len(matching_result.matches),
            unmatched_source_count=unmatched_source_count,
            unmatched_comparison_count=unmatched_comparison_count,
            duplicate_candidate_count=duplicate_candidate_count,
            discrepancy_count=discrepancy_count,
        )

        # 5. Return one consolidated reconciliation result.
        return ReconciliationResult(
            id=matching_result.id,
            account_id=account_id,
            source_name=source_name,
            comparison_name=comparison_name,
            status=ReconciliationRunStatus.COMPLETED,
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
            summary=summary,
            matches=matching_result.matches,
            findings=findings,
        )