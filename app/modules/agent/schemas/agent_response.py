from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AgentResponse(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid", 
    )

    request_id: UUID
    answer: str = Field(min_length=1)
    tool_calls_used: int = Field(ge=0)
    iterations: int = Field(ge=1)