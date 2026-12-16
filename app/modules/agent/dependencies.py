from app.core.config import settings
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