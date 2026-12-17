from pydantic import BaseModel, ConfigDict, Field

class AgentRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid", 
    )

    question: str = Field(
        min_length=1,
        max_length=10_000,
    )