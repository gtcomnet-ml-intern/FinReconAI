from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.modules.analytics.schemas.period import AnalyticsPeriod

class CurrencyAnalytics(BaseModel):
    """
    Financial metrics for a single currency.

    Amounts include all transaction statuses.
    Status-specific amounts are provided separately in
    TransactionStatusBreakdown.
    """

    currency: str = Field(min_length=3, max_length=3)

    total_transaction_count: int = Field(ge=0)
    credit_count: int = Field(ge=0)
    debit_count: int = Field(ge=0)

    total_credit_amount: Decimal = Field(ge=0)
    total_debit_amount: Decimal = Field(ge=0)
    net_movement: Decimal

    model_config = ConfigDict(frozen=True)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def validate_metrics(self):
        if self.credit_count + self.debit_count != self.total_transaction_count:
            raise ValueError(
                "credit_count + debit_count must equal total_transaction_count"
            )

        expected_net = self.total_credit_amount - self.total_debit_amount

        if self.net_movement != expected_net:
            raise ValueError(
                "net_movement must equal total_credit_amount - total_debit_amount"
            )

        return self

class TransactionStatusBreakdown(BaseModel):
    """Transaction metrics grouped by their original status."""

    status: str = Field(min_length=1)

    transaction_count: int = Field(ge=0)
    credit_amount: Decimal = Field(ge=0)
    debit_amount: Decimal = Field(ge=0)

    model_config = ConfigDict(frozen=True)

    @field_validator("status")
    @classmethod
    def normalize_status(cls, value: str) -> str:
        return value.strip().upper()



class FinancialSummary(BaseModel):
    """Account-level financial analytics for a requested period."""

    account_id: UUID
    period: AnalyticsPeriod

    total_transaction_count: int = Field(ge=0)

    currencies: list[CurrencyAnalytics] = Field(default_factory=list)
    status_breakdown: list[TransactionStatusBreakdown] = Field(
        default_factory=list 
    )

    model_config = ConfigDict(frozen=True)

    @model_validator(mode="after")
    def validate_summary(self):
        currency_codes = [item.currency for item in self.currencies]

        if len(currency_codes) != len(set(currency_codes)):
            raise ValueError("Currency analytics must not contain duplicate currencies")

        statuses = [item.status for item in self.status_breakdown]

        if len(statuses) != len(set(statuses)):
            raise ValueError("Status breakdown must not contain duplicate statuses")

        currency_transaction_count = sum(
            item.total_transaction_count for item in self.currencies
        )

        if currency_transaction_count != self.total_transaction_count:
            raise ValueError(
                "Currency transaction counts must equal total_transaction_count"
            )

        status_transaction_count = sum(
            item.transaction_count for item in self.status_breakdown 
        )

        if status_transaction_count != self.total_transaction_count:
            raise ValueError(
                "Status breakdown counts must equal total_transaction_count"
            )

        return self