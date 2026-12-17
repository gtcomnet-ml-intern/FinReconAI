from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

class AgentExecutionPolicy(BaseModel):
    """
    Defines operational limits for an agent execution.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    max_tool_calls: int = Field(default=5, ge=1, le=20)
    max_iterations: int = Field(default=6, ge=1, le=20)
    timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    max_tool_output_chars: int = Field(default=20_000, ge=100)

class AgentExecutionContext(BaseModel):
    """
    Trusted context created by the backend for one agent execution.

    account_id must come from authenticated application context,
    never from the LLM or an untrusted request field.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    account_id: UUID
    request_id: UUID = Field(default_factory=uuid4)
    timezone: str = "UTC"
    policy: AgentExecutionPolicy = Field(
        default_factory=AgentExecutionPolicy
    )

    @field_validator("account_id")
    @classmethod
    def validate_account_id(cls, value: UUID) -> UUID:
        if value.int == 0:
            raise ValueError("Account ID cannot be the zero UUID.")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Invalid timezone.") from None

        return value