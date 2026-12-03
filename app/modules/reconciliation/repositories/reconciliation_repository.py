from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.reconciliation.models import (
    ReconciliationFindingRecord,
    ReconciliationMatchRecord,
    ReconciliationRun,
)
from app.modules.reconciliation.schemas.reconciliation import (
    ReconciliationResult,
)

class ReconciliationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        result: ReconciliationResult,
    ) -> ReconciliationRun:
        summary = result.summary

        run = ReconciliationRun(
            id=result.id,
            account_id=result.account_id,
            source_name=result.source_name,
            comparison_name=result.comparison_name,
            status=result.status.value,
            started_at=result.started_at,
            completed_at=result.completed_at,
            source_transaction_count=summary.source_transaction_count,
            comparison_transaction_count=summary.comparison_transaction_count,
            matched_count=summary.matched_count,
            unmatched_source_count=summary.unmatched_source_count,
            unmatched_comparison_count=summary.unmatched_comparison_count,
            duplicate_candidate_count=summary.duplicate_candidate_count,
            discrepancy_count=summary.discrepancy_count,
        )

        run.matches = [
            ReconciliationMatchRecord(
                source_transaction_id=match.source_transaction_id,
                comparison_transaction_id=match.comparison_transaction_id,
                status=match.status.value,
                strategy=match.strategy.value,
                discrepancies=[
                    discrepancy.value
                    for discrepancy in match.discrepancies
                ],
            )
            for match in result.matches
        ]

        run.findings = [
            ReconciliationFindingRecord(
                id=finding.id,
                discrepancy_type=finding.discrepancy_type.value,
                severity=finding.severity.value,
                description=finding.description,
                source_transaction_ids=[
                    str(transaction_id)
                    for transaction_id in finding.source_transaction_ids
                ],
                comparison_transaction_ids=[
                    str(transaction_id)
                    for transaction_id in finding.comparison_transaction_ids
                ],
                transaction_ids=[
                    str(transaction_id)
                    for transaction_id in finding.transaction_ids
                ],
                evidence=self._json_safe(finding.evidence),
            )
            for finding in result.findings
        ]

        self.session.add(run)
        await self.session.flush()

        return run


    async def get_by_id(
        self,
        *,
        account_id: UUID,
        reconciliation_id: UUID,
    ) -> ReconciliationRun | None:
        statement = (
            select(ReconciliationRun)
            .where(
                ReconciliationRun.id == reconciliation_id,
                ReconciliationRun.account_id == account_id,
            )
            .options(
                selectinload(ReconciliationRun.matches),
                selectinload(ReconciliationRun.findings),
            )
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()


    @classmethod
    def _json_safe(cls, value):
        """Convert values unsupported by JSON into serializable values."""
        from datetime import date, datetime
        from decimal import Decimal
        from enum import Enum
        from uuid import UUID

        if isinstance(value, dict):
            return {
                str(key): cls._json_safe(item)
                for key, item, in value.items()
            }

        if isinstance(value, (list, tuple)):
            return [cls._json_safe(item) for item in value]

        if isinstance(value, (UUID, Decimal)):
            return str(value)

        if isinstance(value, (datetime, date)):
            return value.isoformat()

        if isinstance(value, Enum):
            return value.value

        if value is None or isinstance(value, (str, int, float, bool)):
            return value

        raise TypeError(
            f"Unsupported value for JSON serialization: {type(value).__name__}"
        )