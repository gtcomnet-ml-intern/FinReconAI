from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod


class GetFinancialSummaryInput(BaseModel):
    """Arguments for retrieving a financial summary."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    period: AnalyticsPeriod

class GetFinancialTimeSeriesInput(BaseModel):
    """Arguments for retrieving financial trends."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    period: AnalyticsPeriod

    @model_validator(mode="after")
    def require_granularity(self):
        if self.period.granularity is None:
            raise ValueError(
                "A granularity is required for time-series analytics."
            )
        return self

class CompareFinancialPeriodsInput(BaseModel):
    """Arguments for comparing two financial periods."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    previous_period: AnalyticsPeriod
    current_period: AnalyticsPeriod

class GetReconciliationInput(BaseModel):
    """Arguments for retrieving  a reconciliation result."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reconciliation_id: UUID