from uuid import uuid4
from unittest.mock import AsyncMock

import pytest

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.domain.messages import AgentMessage
from app.modules.agent.domain.tool_call import AgentToolCall
from app.modules.agent.providers.base import BaseLLMProvider
from app.modules.agent.schemas.agent_request import AgentRequest
from app.modules.agent.services.agent_orchestrator import AgentOrchestrator
from app.modules.agent.services.message_builder import AgentMessageBuilder
from app.modules.agent.tools.executor import FinancialToolExecutor
from app.modules.agent.tools.registry import FinancialToolRegistry
from app.modules.agent.tools.financial.reconciliation import (
    ReconciliationRetrievalTool,
)
from app.modules.reconciliation.repositories.reconciliation_repository import (
    ReconciliationRepository,
)
from app.modules.reconciliation.services.reconciliation_persistence import (
    ReconciliationPersistenceService,
)
from tests.integration.reconciliation.test_reconciliation_persistence import make_result

@pytest.mark.asyncio
async def test_agent_retrieves_persisted_reconciliation(
    db_session,
):
    # Arrange: persist a real reconciliation.
    result = make_result()

    repository = ReconciliationRepository(db_session)
    reconciliation_service = ReconciliationPersistenceService(
        repository=repository,
        session=db_session,
    )

    await reconciliation_service.persist(result)

    registry = FinancialToolRegistry()
    registry.register(
        ReconciliationRetrievalTool(reconciliation_service)
    )

    executor = FinancialToolExecutor(registry)

    provider = AsyncMock(spec=BaseLLMProvider)
    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(
                AgentToolCall(
                    call_id="reconciliation_call",
                    tool_name="get_reconciliation",
                    arguments={
                        "reconciliation_id": str(result.id),
                    },
                ),
            ),
        ),
        AgentMessage(
            role="assistant",
            content=(
                "The reconciliation was completed. "
                "One match and one finding were recorded,"
            ),
        ),
    ]

    orchestrator = AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=AgentMessageBuilder(),
    )

    context = AgentExecutionContext(
        account_id=result.account_id,
    )

    # Act
    response = await orchestrator.run(
        request=AgentRequest(
            question=f"Retrieve reconciliation {result.id}."
        ),
        context=context,
    )

    # Assert : orchestration
    assert response.tool_calls_used == 1
    assert response.iterations == 2
    assert "reconciliation was completed" in response.answer.lower()
    assert provider.generate.await_count == 2

    # Assert: the actual tool result returned to the LLM.
    second_call_messages = provider.generate.await_args_list[1].kwargs[
        "messages"
    ]

    tool_messages = [
        message 
        for message in second_call_messages
        if message.role == "tool"
    ]

    assert len(tool_messages) == 1
    assert tool_messages[0].tool_call_id == "reconciliation_call"
    assert tool_messages[0].tool_name == "get_reconciliation"
    assert '"found": true' in tool_messages[0].content.lower()

    reconciliation_data = tool_messages[0].content

    assert str(result.id) in reconciliation_data
    assert "5000.00" in reconciliation_data
    assert "4500.00" in reconciliation_data


@pytest.mark.asyncio
async def test_agent_cannot_retrieve_another_accounts_reconciliation(
    db_session,
):
    # Arrange: create a reconciliation belonging to Account B.
    account_a = uuid4()
    account_b = uuid4()

    result = make_result().model_copy(
        update={
            "id": uuid4(),
            "account_id": account_b,
        }
    )

    repository = ReconciliationRepository(db_session)
    reconciliation_service = ReconciliationPersistenceService(
        repository=repository,
        session=db_session,
    )

    await reconciliation_service.persist(result)

    registry = FinancialToolRegistry()
    registry.register(
        ReconciliationRetrievalTool(reconciliation_service)
    )

    executor = FinancialToolExecutor(registry)

    provider = AsyncMock(spec=BaseLLMProvider)
    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(
                AgentToolCall(
                    call_id="unauthorized_reconciliation_call",
                    tool_name="get_reconciliation",
                    arguments={
                        "reconciliation_id": str(result.id),
                    },
                ),
            ),
        ),
        AgentMessage(
            role="assistant",
            content="The requested reconciliation was not found. [ev_1]",
        ),
    ]

    orchestrator = AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=AgentMessageBuilder(),
    )

    # Account A is the authenticated account.
    context = AgentExecutionContext(account_id=account_a)

    # Act
    response = await orchestrator.run(
        request=AgentRequest(
            question=f"Retrieve reconciliation {result.id}."
        ),
        context=context,
    )

    # Assert 
    assert response.tool_calls_used == 1
    assert response.iterations == 2
    assert "not found" in response.answer.lower()

    second_call_messages = provider.generate.await_args_list[1].kwargs[
        "messages"
    ]

    tool_messages = [
        message 
        for message in second_call_messages
        if message.role == "tool"
    ]

    assert len(tool_messages) == 1
    assert tool_messages[0].tool_call_id == (
        "unauthorized_reconciliation_call"
    )
    assert '"found": false' in tool_messages[0].content.lower()

    # The other account's reconciliation details must not be exposed.
    assert str(result.id) not in tool_messages[0].content
    assert "5000.00" not in tool_messages[0].content

