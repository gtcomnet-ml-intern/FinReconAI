from datetime import datetime

from pydantic import BaseModel, ConfigDict, model_validator

from app.modules.analytics.enums import PeriodGranularity


class AnalyticsPeriod(BaseModel):
    start_at: datetime
    end_at: datetime
    granularity: PeriodGranularity | None = None

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def validate_period(self):
        if self.start_at.tzinfo is None or self.start_at.utcoffset() is None:
            raise ValueError("start_at must be timezone-aware")

        if self.end_at.tzinfo is None or self.end_at.utcoffset() is None:
            raise ValueError("end_at must be timezone-aware")

        if self.start_at >= self.end_at:
            raise ValueError("start_at must be earlier than end_at")

        return self