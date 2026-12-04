from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.reconciliation.api.dependencies import (
    get_current_account_id,
)
from app.modules.reconciliation.api.service_dependencies import (
    get_reconciliation_orchestrator,
)
from app.modules.reconciliation.dependencies import (
    get_reconciliation_persistence_service,
)
from app.modules.reconciliation.schemas.reconciliation_api import (
    ReconciliationCreateRequest,
    ReconciliationFindingResponse,
    ReconciliationMatchResponse,
    ReconciliationResponse,
    ReconciliationSummaryResponse,
)
from app.modules.reconciliation.services.reconciliation_orchestrator import (
    ReconciliationOrchestrator,
)
from app.modules.reconciliation.services.reconciliation_persistence import (
    ReconciliationPersistenceService,
)

router = APIRouter(
    prefix="/reconciliations",
    tags=["Reconciliation"],
)


def _serialize_run(run) -> ReconciliationResponse:
    return ReconciliationResponse(
        id=run.id,
        account_id=run.account_id,
        source_name=run.source_name,
        comparison_name=run.comparison_name,
        status=run.status,
        started_at=run.started_at,
        completed_at=run.completed_at,
        summary=ReconciliationSummaryResponse(
            source_transaction_count=run.source_transaction_count,
            comparison_transaction_count=run.comparison_transaction_count,
            matched_count=run.matched_count,
            unmatched_source_count=run.unmatched_source_count,
            unmatched_comparison_count=run.unmatched_comparison_count,
            duplicate_candidate_count=run.duplicate_candidate_count,
            discrepancy_count=run.discrepancy_count,
        ),
        matches=[
            ReconciliationMatchResponse(
                source_transaction_id=match.source_transaction_id,
                comparison_transaction_id=match.comparison_transaction_id,
                status=match.status,
                strategy=match.strategy,
                discrepancies=match.discrepancies
            )
            for match in run.matches
        ],
        findings=[
            ReconciliationFindingResponse(
                id=finding.id,
                discrepancy_type=finding.discrepancy_type,
                severity=finding.severity,
                description=finding.description,
                source_transaction_ids=finding.source_transaction_ids,
                comparison_transaction_ids=finding.comparison_transaction_ids,
                transaction_ids=finding.transaction_ids,
                evidence=finding.evidence,
            )
            for finding in run.findings
        ],
    )


@router.post(
    "",
    response_model=ReconciliationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_reconciliation(
    payload: ReconciliationCreateRequest,
    account_id: UUID = Depends(get_current_account_id),
    orchestrator:ReconciliationOrchestrator = Depends(
        get_reconciliation_orchestrator
    ),
    persistence_service: ReconciliationPersistenceService = Depends(
        get_reconciliation_persistence_service
    ),
):
    try:
        result = orchestrator.reconcile(
            account_id=account_id,
            source_transactions=payload.source_transactions,
            comparison_transactions=payload.comparison_transactions,
            source_name=payload.source_name,
            comparison_name=payload.comparison_name,
        )

        saved_run = await persistence_service.persist(result)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return _serialize_run(saved_run)

@router.get(
    "/{reconciliation_id}",
    response_model=ReconciliationResponse,
)
async def get_reconciliation(
    reconciliation_id: UUID,
    account_id: UUID = Depends(get_current_account_id),
    persistence_service: ReconciliationPersistenceService = Depends(
        get_reconciliation_persistence_service
    ),
):
    run = await persistence_service.get_run(
        account_id=account_id,
        reconciliation_id=reconciliation_id,
    )

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reconciliation run not found."
        )

    return _serialize_run(run)