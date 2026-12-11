from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.agent.domain.tool_call import AgentToolCall

MessageRole = Literal[
    "system",
    "user",
    "assistant",
    "tool",
]

class AgentMessage(BaseModel):
    """
    Provider-independent conversation message.
    """

    model_config = ConfigDict(frozen=True)

    role: MessageRole
    content: str | None = None

    tool_calls: tuple[AgentToolCall, ...] = Field(
        default_factory=tuple 
    )

    tool_call_id: str | None = None
    tool_name: str | None = None