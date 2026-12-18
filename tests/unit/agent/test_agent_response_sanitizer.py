import pytest

from app.modules.agent.services.response_sanitizer import (
    AgentResponseSanitizer,
)

@pytest.fixture
def sanitizer():
    return AgentResponseSanitizer()


def test_redacts_api_keys_from_final_answer(sanitizer):
    answer = (
        "Your account is healthy. "
        "Internal api_key=sk-secret123 was detected."
    )

    result = sanitizer.sanitize(answer)

    assert "sk-secret123" not in result
    assert "[REDACTED]" in result
    assert "Your account is healthy." in result


def test_redacts_bearer_tokens(sanitizer):
    answer = "The token was Bearer abc123.secret456."

    result = sanitizer.sanitize(answer)

    assert "abc123.secret456" not in result
    assert "Bearer [REDACTED]" in result

def test_redacts_database_connection_strings(sanitizer):
    answer = (
        "Database connection: "
        "postgresql://admin:secret@localhost:5432/finrecon"
    )

    result = sanitizer.sanitize(answer)

    assert "admin:secret" not in result
    assert "localhost:5432" not in result
    assert "[REDACTED_CONNECTION_STRING]" in result

def test_redacts_private_key_material(sanitizer):
    answer = """
    Private key:
    -----BEGIN PRIVATE KEY-----
    confidential-key-material
    -----END PRIVATE KEY-----
    """

    result = sanitizer.sanitize(answer)

    assert "confidential-key-material" not in result
    assert "[REDACTED_PRIVATE_KEY]" in result


def test_redacts_cloud_access_key_identifier(sanitizer):
    answer = "Internal key: AKIA1234567890ABCDEF"

    result = sanitizer.sanitize(answer)

    assert "AKIA1234567890ABCDEF" not in result
    assert "[REDACTED_ACCESS_KEY]" in result

def test_preserves_legitimate_financial_answers(sanitizer):
    answer = (
        "Your January NGN credits were 50000.00 "
        "and your debits were 15000.00."
    )

    assert sanitizer.sanitize(answer) == answer

def test_strips_surronding_whitespace(sanitizer):
    assert sanitizer.sanitize("  Financial summary   ") == (
        "Financial summary"
    )

def test_rejects_non_string_response(sanitizer):
    with pytest.raises(TypeError):
        sanitizer.sanitize(123)

def test_sanitizer_handles_empty_response(sanitizer):
    assert sanitizer.sanitize("   ") == ""