from decimal import Decimal

import httpx
import pytest
import respx

from app.core.config import settings
from app.modules.integration.clients.fintech_client import FintechClient
from app.modules.integration.exceptions import (
    FintechAPIAuthenticationError,
)

@pytest.mark.asyncio
async def test_fintech_client_sends_bearer_token():
    config = settings.model_copy(
        update={
            "FINTECH_API_BASE_URL": "https://fintech.test",
            "FINTECH_API_TOKEN": "test-token",
            "FINTECH_API_MAX_RETRIES": 0,
        }
    )

    with respx.mock(base_url="https://fintech.test") as router:
        route = router.get("/test").mock(
            return_value=httpx.Response(
                200,
                json={"status": "ok"}
            )
        )

        async with FintechClient(config) as client:
            result = await client.get("/test")

        assert result == {"status": "ok"}
        assert route.calls[0].request.headers["Authorization"] == (
            "Bearer test-token"
        )

@pytest.mark.asyncio
async def test_fintech_client_preserves_decimal_precision():
    config = settings.model_copy(
        update={
            "FINTECH_API_BASE_URL": "https://fintech.test",
            "FINTECH_API_MAX_RETRIES": 0,
        }
    )

    with respx.mock(base_url="https://fintech.test") as router:
        router.get("/amount").mock(
            return_value=httpx.Response(
                200,
                content=b'{"amount": 0.1}',
            )
        )

        async with FintechClient(config) as client:
            result = await client.get("/amount")

        assert result["amount"] == Decimal("0.1")

@pytest.mark.asyncio
async def test_fintech_client_raises_authentication_error():
    config = settings.model_copy(
        update={
            "FINTECH_API_BASE_URL": "https://fintech.test",
            "FINTECH_API_MAX_RETRIES": 0,
        }
    )

    with respx.mock(base_url="https://fintech.test") as router:
        router.get("/protected").mock(
            return_value=httpx.Response(401)
        )

        async with FintechClient(config) as client:
            with pytest.raises(FintechAPIAuthenticationError):
                await client.get("/protected")