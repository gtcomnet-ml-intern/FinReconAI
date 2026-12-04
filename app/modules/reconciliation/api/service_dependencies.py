from fastapi import Depends

from app.modules.reconciliation.services.duplicate_detection import (
    TransactionDuplicateDetectionService,
)
from app.modules.reconciliation.services.missing_transaction_detection import(
    TransactionMissingDetectionService,
)
from app.modules.reconciliation.services.reconciliation_orchestrator import (
    ReconciliationOrchestrator,
)
from app.modules.reconciliation.services.transaction_matching import (
    TransactionMatchingService,
)
from app.modules.reconciliation.services.discrepancy_detection import (
    TransactionDiscrepancyDetectionService,
)

def get_reconciliation_orchestrator() -> ReconciliationOrchestrator:
    discrepancy_detector = TransactionDiscrepancyDetectionService()

    matching_service = TransactionMatchingService(
        discrepancy_detector=discrepancy_detector,
    )

    return ReconciliationOrchestrator(
        matching_service=matching_service,
        duplicate_detector=TransactionDuplicateDetectionService(),
        missing_detector=TransactionMissingDetectionService(),
    )