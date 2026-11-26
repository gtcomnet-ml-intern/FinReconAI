from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

class Transaction(BaseModel):
    id: UUID
    account_id: UUID
    reference: str
    amount: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)

    transaction_type: Literal["CREDIT", "DEBIT"]
    status: str

    description: str | None = None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        frozen=True,
    )

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    @field_validator("created_at", "updated_at")
    @classmethod
    def require_timezone(
        cls,
        value: datetime,
    ) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Datetime must include timezone information")

        return value