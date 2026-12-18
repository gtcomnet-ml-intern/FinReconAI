from pydantic import BaseModel, ConfigDict, Field


class AgentEvidenceRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    data: dict
