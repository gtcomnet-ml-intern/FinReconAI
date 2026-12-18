import pytest

from app.modules.agent.services.sensitive_data_redactor import (
    SensitiveDataRedactor,
)

@pytest.fixture
def redactor():
    return SensitiveDataRedactor()

def test_redacts_api_key(redactor):
    value = "api_key=sk-test-secret123"

    result = redactor.redact_text(value)

    assert "sk-test-secret123" not in result
    assert "[REDACTED]" in result

def test_redacts_password(redactor):
    value = "password=super-secret-password"

    result = redactor.redact_text(value)

    assert "super-secret-password" not in result
    assert "[REDACTED]" in result

def test_redacts_bearer_token(redactor):
    value = "Authorization: Bearer abc123.secret456"

    result = redactor.redact_text(value)

    assert "abc123.secret456" not in result
    assert "Bearer [REDACTED]" in result

def test_redacts_jwt(redactor):
    token = (
        "eyJhbGciOiJIUzI1NiJ9."
        "eyJzdWIiOiIxMjMONTYifQ."
        "signature123456"
    )

    result = redactor.redact_text(token)

    assert token not in result
    assert "[REDACTED_JWT]" in result 

def test_preserves_financial_values(redactor):
    data = {
        "amount": "5000.00",
        "currency": "NGN",
        "transaction_type": "CREDIT",
        "description": "Customer payment",
    }

    result = redactor.redact_value(data)

    assert result == data

def test_recursively_redacts_nested_values(redactor):
    data = {
        "transaction": {
            "description": "password=secret123",
            "amount": "5000.00",
        },
        "metadata": [
            "api_key=secret456",
            "normal financial metadata",
        ],
    }

    result = redactor.redact_value(data)

    assert "secret123" not in result["transaction"]["description"]
    assert "secret456" not in result["metadata"][0]
    assert result["transaction"]["amount"] == "5000.00"

def test_rejects_non_string_text_input(redactor):
    with pytest.raises(TypeError):
        redactor.redact_text(123)