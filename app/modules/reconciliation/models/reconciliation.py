from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

class ReconciliationRun(Base):
    __tablename__ = "reconciliation_runs"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    account_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    source_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    comparison_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    source_transaction_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    comparison_transaction_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    matched_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    unmatched_source_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    unmatched_comparison_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    duplicate_candidate_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    discrepancy_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    matches: Mapped[list["ReconciliationMatchRecord"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    findings: Mapped[list["ReconciliationFindingRecord"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        Index(
            "ix_reconciliation_runs_account_started",
            "account_id",
            "started_at",
        ),
    )


class ReconciliationMatchRecord(Base):
    __tablename__ = "reconciliation_matches"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    reconciliation_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("reconciliation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    source_transaction_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    comparison_transaction_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )
    strategy: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    discrepancies: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    run: Mapped["ReconciliationRun"] = relationship(
        back_populates="matches",
    )

class ReconciliationFindingRecord(Base):
    __tablename__ = "reconciliation_findings"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    reconciliation_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("reconciliation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    discrepancy_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )

    source_transaction_ids: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    comparison_transaction_ids: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    transaction_ids: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    evidence: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    run: Mapped["ReconciliationRun"] = relationship(
        back_populates="findings",
    )