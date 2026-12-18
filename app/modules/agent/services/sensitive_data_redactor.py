import re

class SensitiveDataRedactor:
    """
    Redacts common credentials and sensitive authentication values.

    This is a defence-in-depth measure, not a substitute for
    restricting which fields financial tools retrieve.
    """

    PATTERNS = (
        # API keys and secret keys.
        (
            re.compile(
                r"(?i)\b(api[_-]?key|secret[_-]?key)"
                r"(\s*[:=]\s*)"
                r"([^\s,;]+)"
            ),
            r"\1\2[REDACTED]",
        ),

        # Passwords and client secrets.
        (
            re.compile(
                r"(?i)\b(password|passwd|client[_-]?secret)"
                r"(\s*[:=]\s*)"
                r"([^\s,;]+)"
            ),
            r"\1\2[REDACTED]",
        ),

        # Bearer tokens.
        (
            re.compile(
                r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"
            ),
            "Bearer [REDACTED]",
        ),

        # Common JWT format.
        (
            re.compile(
                r"\beyJ[A-Za-z0-9_-]{5,}"
                r"\.[A-Za-z0-9_-]{5,}"
                r"\.[A-Za-z0-9_-]{5,}\b"
            ),
            "[REDACTED_JWT]",
        ),
    )

    def redact_text(self, value: str) -> str:
        if not isinstance(value, str):
            raise TypeError("Expected a string.")

        redacted = value 

        for pattern, replacement in self.PATTERNS:
            redacted = pattern.sub(
                replacement,
                redacted, 
            )

        return redacted

    def redact_value(self, value):
        """
        Recursively redact sensitive strings in JSON-like data.
        """

        if isinstance(value, str):
            return self.redact_text(value)

        if isinstance(value, dict):
            return {
                key: self.redact_value(item)
                for key, item in value.items()
            }

        if isinstance(value, list):
            return [
                self.redact_value(item)
                for item in value 
            ]

        if isinstance(value, tuple):
            return tuple(
                self.redact_value(item)
                for item in value 
            )

        return value 