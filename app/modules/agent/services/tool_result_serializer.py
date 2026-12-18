import json

from app.modules.agent.domain.tool_call import AgentToolResult
from app.modules.agent.services.sensitive_data_redactor import (
    SensitiveDataRedactor,
)


class ToolResultSerializer:
    """
    Serializes financial tool results after sensitive-data redaction.
    """

    def __init__(
        self,
        redactor: SensitiveDataRedactor | None = None,
    ) -> None:
        self.redactor = redactor or SensitiveDataRedactor()

    def serialize(self, result: AgentToolResult) -> str:
        sanitized_result = self.redactor.redact_value(
            result.model_dump(mode="json")
        )

        payload = {
            "data_classification": "UNTRUSTED_FINANCIAL_DATA",
            "tool_name": result.tool_name,
            "result": sanitized_result,
        }

        return json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        )

    
def serialize_tool_result(result: AgentToolResult) -> str:
   """
   Backward-compatible serialization helper.
   """
   return ToolResultSerializer().serialize(result)