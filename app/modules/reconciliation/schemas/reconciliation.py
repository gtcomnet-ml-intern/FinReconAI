from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4 

from pydantic import BaseModel, ConfigDict, Field

from app.modules.reconciliation.enums import (
    DiscrepancyType,
    FindingSeverity,
    MatchStrategy,
    ReconciliationMatchStatus,
    ReconciliationRunStatus,
)

class ReconciliationMatch(BaseModel):
    """Represents a matched pair of transactions."""

    source_transaction_id: UUID
    comparison_transaction_id: UUID

    status: ReconciliationMatchStatus

    strategy: MatchStrategy = MatchStrategy.EXACT_REFERENCE

    discrepancies: list[DiscrepancyType] = Field(
        default_factory=list 
    )

    model_config = ConfigDict(frozen=True)

class ReconciliationFinding(BaseModel):
    """A discrepancy or other reconciliation observation."""

    id: UUID = Field(default_factory=uuid4)

    discrepancy_type: DiscrepancyType
    severity: FindingSeverity

    description: str

    source_transaction_ids: list[UUID] = Field(
        default_factory=list 
    )

    comparison_transaction_ids: list[UUID] = Field(
        default_factory=list
    )

    # Supporting evidence, not an independent financial calculation.
    evidence: dict[str, str | int | Decimal | bool | None] = Field(
        default_factory=dict 
    )

    transaction_ids: list[UUID] = Field(default_factory=list)

    model_config = ConfigDict(frozen=True)

class ReconciliationSummary(BaseModel):
    """Aggregated counts for a reconciliation run."""

    source_transaction_count: int = Field(ge=0)
    comparison_transaction_count: int = Field(ge=0)

    matched_count: int = Field(ge=0, default=0)

    unmatched_source_count: int = Field(ge=0, default=0)
    unmatched_comparison_count: int = Field(ge=0, default=0)

    duplicate_candidate_count: int = Field(ge=0, default=0)
    discrepancy_count: int = Field(ge=0, default=0)

    model_config = ConfigDict(frozen=True)

class ReconciliationResult(BaseModel):
    """Complete output of a reconciliation execution."""

    id: UUID = Field(default_factory=uuid4)

    account_id: UUID

    source_name: str
    comparison_name: str | None = None

    status: ReconciliationRunStatus = (
        ReconciliationRunStatus.COMPLETED
    )

    started_at: datetime
    completed_at: datetime

    summary: ReconciliationSummary

    matches: list[ReconciliationMatch] = Field(
        default_factory=list 
    )

    findings: list[ReconciliationFinding] = Field(
        default_factory=list
    )

    model_config = ConfigDict(frozen=True)