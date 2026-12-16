from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.schemas.tool_contracts import  GET_RECONCILIATION
from app.modules.agent.schemas.tool_inputs import GetReconciliationInput
from app.modules.agent.tools.base import BaseFinancialTool
from app.modules.reconciliation.schemas.reconciliation_api import (
    ReconciliationResponse,
    ReconciliationSummaryResponse,
    ReconciliationMatchResponse,
    ReconciliationFindingResponse,
)
from app.modules.reconciliation.services.reconciliation_persistence import (
    ReconciliationPersistenceService,
)

class ReconciliationRetrievalTool(BaseFinancialTool):
    """
    Retrieves an existing reconciliation belonging to the 
    authenticated account.
    """

    contract = GET_RECONCILIATION

    def __init__(
        self,
        reconciliation_service: ReconciliationPersistenceService,
    ) -> None:
        self.reconciliation_service = reconciliation_service

    async def execute(
        self,
        *,
        arguments: BaseModel,
        context: AgentExecutionContext,
    ) -> dict[str, Any]:

        if not isinstance(arguments, GetReconciliationInput):
            raise TypeError("Invalid reconciliation arguments.")

        run = await self.reconciliation_service.get_run(
            account_id=context.account_id,
            reconciliation_id=arguments.reconciliation_id,
        )

        if run is None:
            return {
                "found": False,
                "message": "Reconciliation was not found."
            }

        response = ReconciliationResponse(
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
                    discrepancies=match.discrepancies,
                )
                for match in run.matches
            ],
            findings=[
                ReconciliationFindingResponse(
                    id=finding.id,
                    discrepancy_type=finding.discrepancy_type,
                    severity=finding.severity,
                    description=finding.description,
                    source_transaction_ids=[
                        UUID(str(value))
                        for value in finding.source_transaction_ids
                    ],
                    comparison_transaction_ids=[
                        UUID(str(value))
                        for value in finding.comparison_transaction_ids
                    ],
                    transaction_ids=[
                        UUID(str(value))
                        for value in finding.transaction_ids
                    ],
                    evidence=finding.evidence,
                )
                for finding in run.findings
            ],
        )

        return {
            "found": True,
            "reconciliation": response.model_dump(mode="json")
        }