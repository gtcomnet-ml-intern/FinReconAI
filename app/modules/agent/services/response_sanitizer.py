import re

from app.modules.agent.services.sensitive_data_redactor import (
    SensitiveDataRedactor,
)

class AgentResponseSanitizer:
    """
    Removes recognizable credentials and internal connection
    details from customer-facing agent responses.

    This is a final defence-in-depth layer. It does not replace
    restricting the data retrieved by financial tools.
    """

    INTERNAL_PATTERNS = (
        # Database and cache connection URLs.
        (
            re.compile(
                r"(?i)\b(?:postgres(?:ql)?|mysql|redis|mongodb)"
                r"://[^\s\"'<>]+"
            ),
            "[REDACTED_CONNECTION_STRING]",
        ),

        # PEM private key material.
        (
            re.compile(
                r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
                r".*?"
                r"-----END [A-Z ]*PRIVATE KEY-----",
                re.DOTALL,
            ),
            "[REDACTED_PRIVATE_KEY]",
        ),

        # Common cloud access key identifiers.
        (
            re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
            "[REDACTED_ACCESS_KEY]",
        ),
    )

    def __init__(
        self,
        redactor: SensitiveDataRedactor | None = None,
    ) -> None:
        self.redactor = redactor or SensitiveDataRedactor()

    def sanitize(self, answer: str) -> str:
        if not isinstance(answer, str):
            raise TypeError("Agent response must be a string.")

        sanitized = self.redactor.redact_text(answer)

        for pattern, replacement in self.INTERNAL_PATTERNS:
            sanitized = pattern.sub(
                replacement,
                sanitized,
            )

        return sanitized.strip()