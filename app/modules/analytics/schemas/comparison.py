from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.analytics.schemas.period import AnalyticsPeriod

class MetricComparison(BaseModel):
    previous_value: Decimal
    current_value: Decimal
    absolute_change: Decimal
    percentage_change: Decimal | None = None


    model_config = ConfigDict(frozen=True)

class CurrencyPeriodComparison(BaseModel):
    currency: str = Field(min_length=3, max_length=3)

    transaction_count: MetricComparison
    credit_count: MetricComparison
    debit_count: MetricComparison

    total_credit_amount: MetricComparison
    total_debit_amount: MetricComparison
    net_movement: MetricComparison

    model_config = ConfigDict(frozen=True)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

class StatusPeriodComparison(BaseModel):
    status: str = Field(min_length=1)
    transaction_count: MetricComparison

    model_config = ConfigDict(frozen=True)

    @field_validator("status")
    @classmethod
    def normalize_status(cls, value: str) -> str:
        return value.strip().upper()


class FinancialPeriodComparison(BaseModel):
    account_id: UUID

    previous_period: AnalyticsPeriod
    current_period: AnalyticsPeriod

    transaction_count: MetricComparison

    currencies: list[CurrencyPeriodComparison] = Field(
        default_factory=list 
    )

    statuses: list[StatusPeriodComparison] = Field(
        default_factory=list 
    )

    model_config = ConfigDict(frozen=True)