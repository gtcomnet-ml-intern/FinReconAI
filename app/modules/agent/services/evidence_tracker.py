from app.modules.agent.domain.evidence import AgentEvidenceRecord
from app.modules.agent.domain.tool_call import AgentToolResult


class FinancialEvidenceTracker:
    """
    Tracks successful tool results available to support an agent response.
    """

    def __init__(self) -> None:
        self._records: dict[str, AgentEvidenceRecord] = {}

    def record(self, result: AgentToolResult) -> None:
        if not result.success or result.data is None:
            return

        if result.call_id in self._records:
            raise ValueError("Duplicate evidence call ID.")

        self._records[result.call_id] = AgentEvidenceRecord(
            call_id=result.call_id,
            tool_name=result.tool_name,
            data=result.data,
        )

    def get(self, call_id: str) -> AgentEvidenceRecord | None:
        return self._records.get(call_id)

    def list_records(self) -> tuple[AgentEvidenceRecord, ...]:
        return tuple(self._records.values())

    def has_evidence(self) -> bool:
        return bool(self._records)
