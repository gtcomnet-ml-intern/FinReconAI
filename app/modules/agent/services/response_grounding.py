import re

from app.modules.agent.services.evidence_tracker import (
    FinancialEvidenceTracker,
)


class UngroundedResponseError(Exception):
    pass


class AgentResponseGroundingValidator:
    EVIDENCE_PATTERN = re.compile(
        r"\[evidence:([A-Za-z0-9_-]+)\]"
    )

    def validate(
        self,
        *,
        answer: str,
        evidence_tracker: FinancialEvidenceTracker,
    ) -> None:
        references = self.EVIDENCE_PATTERN.findall(answer)

        # If tools produced evidence, the final answer must cite it.
        if evidence_tracker.has_evidence() and not references:
            raise UngroundedResponseError(
                "The response contains no financial evidence references."
            )

        # Every supplied reference must point to a successful tool call.
        for call_id in references:
            if evidence_tracker.get(call_id) is None:
                raise UngroundedResponseError(
                    "The response references unavailable evidence."
                )
