from fastapi import Depends
from uuid import UUID

from app.core.auth.dependencies import get_current_account_id
from app.core.config import settings

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.providers.openai_provider import OpenAIProvider

def get_llm_provider() -> OpenAIProvider:
    if settings.OPENAI_API_KEY is None:
        raise RuntimeError(
            "OPENAI_API_KEY is not configured."
        )

    return OpenAIProvider(
        api_key=settings.OPENAI_API_KEY,
        model=settings.OPENAI_MODEL,
        timeout_seconds=settings.OPENAI_TIMEOUT_SECONDS,
    )

def get_agent_execution_context(
    account_id: UUID = Depends(get_current_account_id),
) -> AgentExecutionContext:
    """
    Construct the agent context from the authenticated account.

    The account ID is injected by the trusted authentication
    dependency, not supplied by the LLM.
    """
    return AgentExecutionContext(
        account_id=account_id,
    )