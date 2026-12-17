from uuid import uuid4

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.prompts.system import FINRECON_SYSTEM_PROMPT
from app.modules.agent.schemas.agent_request import AgentRequest
from app.modules.agent.services.message_builder import AgentMessageBuilder


def test_builds_system_and_user_messages():
    builder = AgentMessageBuilder()

    request = AgentRequest(
        question="Summarize my January transactions."
    )

    context = AgentExecutionContext(
        account_id=uuid4(),
    )

    messages = builder.build_initial_messages(
        request=request,
        context=context,
    )

    assert len(messages) == 2

    assert messages[0].role == "system"
    assert messages[0].content is not None
    assert FINRECON_SYSTEM_PROMPT in messages[0].content

    assert messages[1].role == "user"
    assert messages[1].content == request.question

def test_includes_customer_timezone_in_system_message():
    builder = AgentMessageBuilder()

    request = AgentRequest(
        question="Summarize my transactions."
    )

    context = AgentExecutionContext(
        account_id=uuid4(),
        timezone="Africa/Lagos",
    )

    messages = builder.build_initial_messages(
        request=request,
        context=context,
    )

    assert "Africa/Lagos" in messages[0].content

def test_does_not_include_account_id_in_messages():
    builder = AgentMessageBuilder()

    account_id = uuid4()

    context = AgentExecutionContext(
        account_id = account_id,
    )

    request = AgentRequest(
        question="Summarize my transactions."
    )

    messages = builder.build_initial_messages(
        request=request,
        context=context,
    )

    combined_content = " ".join(
        message.content or ""
        for message in messages 
    )

    assert str(account_id) not in combined_content 

def test_preserves_customer_question():
    builder = AgentMessageBuilder()

    question = "Compare my January and February transactions."

    messages = builder.build_initial_messages(
        request=AgentRequest(question=question),
        context=AgentExecutionContext(account_id=uuid4()),
    )

    assert messages[1].content == question 