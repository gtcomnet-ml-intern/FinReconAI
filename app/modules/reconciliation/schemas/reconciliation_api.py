from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
    MatchStrategy,
    ReconciliationRunStatus,
    ReconciliationMatchStatus,
)

class ReconciliationCreateRequest(BaseModel):
    source_name: str = Field(min_length=1, max_length=100)
    comparison_name: str = Field(min_length=1, max_length=100)

    source_transactions: list[Transaction]
    comparison_transactions: list[Transaction]

    model_config = ConfigDict(extra="forbid")

class ReconciliationSummaryResponse(BaseModel):
    source_transaction_count: int
    comparison_transaction_count: int
    matched_count: int
    unmatched_source_count: int
    unmatched_comparison_count: int
    duplicate_candidate_count: int
    discrepancy_count: int

class ReconciliationMatchResponse(BaseModel):
    source_transaction_id: UUID
    comparison_transaction_id: UUID
    status: ReconciliationMatchStatus
    strategy: MatchStrategy
    discrepancies: list[DiscrepancyType]

class ReconciliationFindingResponse(BaseModel):
    id: UUID
    discrepancy_type: DiscrepancyType
    severity: FindingSeverity
    description: str
    source_transaction_ids: list[UUID]
    comparison_transaction_ids: list[UUID]
    transaction_ids: list[UUID]
    evidence: dict

class ReconciliationResponse(BaseModel):
    id: UUID
    account_id: UUID
    source_name: str
    comparison_name: str | None
    status: ReconciliationRunStatus
    started_at: datetime
    completed_at: datetime
    summary: ReconciliationSummaryResponse
    matches: list[ReconciliationMatchResponse]
    findings: list[ReconciliationFindingResponse]