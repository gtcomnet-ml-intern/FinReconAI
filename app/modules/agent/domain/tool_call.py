from typing import Any

from pydantic import BaseModel, ConfigDict, Field

class AgentToolCall(BaseModel):
    """
    Provider-independent representation of a requested tool call.
    """

    model_config = ConfigDict(frozen=True)

    call_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)

class AgentToolResult(BaseModel):
    """
    Normalized result returned by a registered tool.
    """

    model_config = ConfigDict(frozen=True)

    call_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    success: bool
    data: dict[str, Any] | None = None
    error: str | None = None

    