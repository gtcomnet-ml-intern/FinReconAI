from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

class FintechTransaction(BaseModel):
    id: UUID
    account_id: UUID
    reference: str
    amount: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    transaction_type: str
    status: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        extra="ignore",
    )

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    @field_validator("transaction_type")
    @classmethod
    def normalize_transaction_type(cls, value: str) -> str:
        normalized = value.upper()

        if normalized not in {"CREDIT", "DEBIT"}:
            raise ValueError("Invalid transaction type")

        return normalized