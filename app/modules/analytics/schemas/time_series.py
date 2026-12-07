from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.analytics import (
    CurrencyAnalytics,
    TransactionStatusBreakdown,
)

class TimeSeriesBucket(BaseModel):
    bucket_start: datetime
    bucket_end: datetime
    total_transaction_count: int = Field(ge=0)
    currencies: list[CurrencyAnalytics] = Field(default_factory=list)
    status_breakdown: list[TransactionStatusBreakdown] = Field(
        default_factory=list
    )

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def validate_bucket(self):
        if self.bucket_start.tzinfo is None or self.bucket_start.utcoffset() is None:
            raise ValueError("bucket_start must be timezone-aware")

        if self.bucket_end.tzinfo is None or self.bucket_end.utcoffset() is None:
            raise ValueError("bucket_end must be timezone-aware")

        if self.bucket_start >= self.bucket_end:
            raise ValueError("bucket_start must be earlier than bucket_end")

        currency_count = sum(
            item.total_transaction_count for item in self.currencies
        )
        status_count = sum(
            item.transaction_count for item in self.status_breakdown 
        )

        if currency_count != self.total_transaction_count:
            raise ValueError("Currency counts must equal bucket transaction count")

        if status_count != self.total_transaction_count:
            raise ValueError("Status counts must equal bucket transaction count")

        return self

class TimeSeriesAnalytics(BaseModel):
    account_id: UUID
    period_start: datetime
    period_end: datetime
    granularity: PeriodGranularity
    buckets: list[TimeSeriesBucket] = Field(default_factory=list)

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def validate_period(self):
        if self.period_start.tzinfo is None or self.period_start.utcoffset() is None:
            raise ValueError("period_start must be timezone_aware")

        if self.period_end.tzinfo is None or self.period_end.utcoffset() is None:
            raise ValueError("Period_end must be timezone-aware")

        if self.period_start >= self.period_end:
            raise ValueError("period_start must be earlier than period_end")

        return self