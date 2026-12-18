from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError


from app.core.auth.dependencies import get_current_account_id
from app.modules.agent.dependencies import get_agent_execution_context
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
            account_id=UUID(int=0),
        )

def test_context_rejects_invalid_timezone():
    with pytest.raises(ValidationError):
        AgentExecutionContext(
            account_id=uuid4(),
            timezone="Invalid/Timezone",
        )

def test_context_rejects_unexpected_fields():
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

def test_execution_policy_rejects_invalid_limits():
    with pytest.raises(ValidationError):
        AgentExecutionPolicy(max_tool_calls=0)

    with pytest.raises(ValidationError):
        AgentExecutionPolicy(max_iterations=21)

def test_agent_context_is_constructed_from_authenticated_account():
    account_id = uuid4()

    context = get_agent_execution_context(account_id=account_id)

    assert context.account_id == account_id

@pytest.mark.asyncio
async def test_account_dependency_fails_closed_until_auth_is_integrated():
    with pytest.raises(HTTPException) as exc_info:
        await get_current_account_id()

    assert exc_info.value.status_code == 501