from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.agent.schemas.agent_request import AgentRequest
from app.modules.agent.schemas.agent_response import AgentResponse

def test_agent_request_accepts_valid_question():
    request = AgentRequest(
        question="Summarize my January transactions."
    )

    assert request.question == "Summarize my January transactions."

def test_agent_request_rejects_empty_questions():
    with pytest.raises(ValidationError):
        AgentRequest(question="")

def test_agent_request_rejects_extra_field():
    with pytest.raises(ValidationError):
        AgentRequest(
            question="Summarize my transactions.",
            account_id=str(uuid4())
        )

def test_agent_response_accepts_valid_data():
    request_id = uuid4()

    response = AgentResponse(
        request_id=request_id,
        answer="Your account recorded 20 transactions.",
        tool_calls_used=1,
        iterations=2,
    )

    assert response.request_id == request_id
    assert response.tool_calls_used == 1
    assert response.iterations == 2


def test_agent_response_rejects_negative_tool_calls():
    with pytest.raises(ValidationError):
        AgentResponse(
            request_id=uuid4(),
            answer="Summary.",
            tool_calls_used=-1,
            iterations=1,
        )

def test_agent_response_rejects_empty_answer():
    with pytest.raises(ValidationError):
        AgentResponse(
            request_id=uuid4(),
            answer="",
            tool_calls_used=0,
            iterations=1,
        )