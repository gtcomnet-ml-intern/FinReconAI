from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.agent.domain.context import (
    AgentExecutionContext,
    AgentExecutionPolicy,
)

def test_context_accepts_valid_account_id():
    account_id = uuid4()

    context = AgentExecutionContext(
        account_id=account_id,
    )

    assert context.account_id == account_id
    assert context.timezone == "UTC"

def test_context_rejects_zero_account_id():
    with pytest.raises(ValidationError):
        AgentExecutionContext(
            account_id=uuid4().__class__(int=0),
        )

def test_context_rejects_invalid_timezone():
    with pytest.raises(ValidationError):
        AgentExecutionContext(
            account_id=uuid4(),
            timezone="Invalid/Timezone",
        )

def test_context_rejcts_unknown_fields():
    with pytest.raises(ValidationError):
        AgentExecutionContext(
            account_id=uuid4(),
            tenant_id=uuid4(),
        )

def test_context_is_immutable():
    context = AgentExecutionContext(
        account_id=uuid4(),
    )

    with pytest.raises(ValidationError):
        context.account_id = uuid4()

def test_execution_policy_rejects_invalida_limits():
    with pytest.raises(ValidationError):
        AgentExecutionPolicy(max_tool_calls=0)

    with pytest.raises(ValidationError):
        AgentExecutionPolicy(max_iterations=21)