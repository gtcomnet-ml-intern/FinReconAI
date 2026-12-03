from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
    MatchStrategy,
    ReconciliationMatchStatus,
    ReconciliationRunStatus,
)
from app.modules.reconciliation.repositories.reconciliation_repository import (
    ReconciliationRepository,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationFinding,
    ReconciliationMatch,
    ReconciliationResult,
    ReconciliationSummary,
)
from app.modules.reconciliation.services.reconciliation_persistence import (
    ReconciliationPersistenceService,
)

def make_result():
    account_id = uuid4()
    source_id = uuid4()
    comparison_id = uuid4()
    now = datetime.now(timezone.utc)

    return ReconciliationResult(
        account_id=account_id,
        source_name="fintech",
        comparison_name="bank_statement",
        status=ReconciliationRunStatus.COMPLETED,
        started_at=now,
        completed_at=now,
        summary=ReconciliationSummary(
            source_transaction_count=1,
            comparison_transaction_count=1,
            matched_count=1,
            unmatched_source_count=0,
            unmatched_comparison_count=0,
            duplicate_candidate_count=0,
            discrepancy_count=1,
        ),
        matches=[
            ReconciliationMatch(
                source_transaction_id=source_id,
                comparison_transaction_id=comparison_id,
                status=ReconciliationMatchStatus.DISCREPANCY,
                strategy=MatchStrategy.EXACT_REFERENCE,
                discrepancies=[DiscrepancyType.AMOUNT_MISMATCH],
            )
        ],
        findings=[
            ReconciliationFinding(
                discrepancy_type=DiscrepancyType.AMOUNT_MISMATCH,
                severity=FindingSeverity.WARNING,
                description="Transaction amounts do not match.",
                source_transaction_ids=[source_id],
                comparison_transaction_ids=[comparison_id],
                evidence={
                    "source_amount": Decimal("5000.00"),
                    "comparison_amount": Decimal("4500.00"),
                },
            )
        ],
    )

@pytest.mark.asyncio
async def test_persist_and_retrieve_reconciliation(
    db_session,
):
    result = make_result()

    repository = ReconciliationRepository(db_session)
    service = ReconciliationPersistenceService(
        repository=repository,
        session=db_session,
    )

    saved_run = await service.persist(result)

    assert saved_run.id == result.id
    assert saved_run.account_id == result.account_id
    assert saved_run.status == ReconciliationRunStatus.COMPLETED.value

    retrieved = await service.get_run(
        account_id=result.account_id,
        reconciliation_id=result.id,
    )

    assert retrieved is not None
    assert len(retrieved.matches) == 1
    assert len(retrieved.findings) == 1

    evidence = retrieved.findings[0].evidence
    assert evidence["source_amount"] == "5000.00"
    assert evidence["comparison_amount"] == "4500.00"

@pytest.mark.asyncio
async def test_cannot_retrieve_another_accounts_reconciliation(
    db_session,
):
    result = make_result()

    repository = ReconciliationRepository(db_session)
    service = ReconciliationPersistenceService(
        repository=repository,
        session=db_session,
    )

    await service.persist(result)

    retrieved = await service.get_run(
        account_id=uuid4(),
        reconciliation_id=result.id,
    )

    assert retrieved is None

    