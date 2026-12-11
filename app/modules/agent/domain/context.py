from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

class AgentExecutionPolicy(BaseModel):
    """
    Defines operational limits for an agent execution.
    """

    model_config = ConfigDict(frozen=True)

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

    model_config = ConfigDict(frozen=True)

    account_id: UUID
    request_id: UUID = Field(default_factory=uuid4)
    timezone: str = "UTC"
    policy: AgentExecutionPolicy = Field(
        default_factory=AgentExecutionPolicy
    )