import asyncio
import json
import logging
from decimal import Decimal
from typing import Any

import httpx

from app.core.config import Settings, settings
from app.modules.integration.exceptions import (
    FintechAPIAuthenticationError,
    FintechAPIConnectionError,
    FintechAPIRequestError,
    FintechAPIResponseError,
)

logger = logging.getLogger(__name__)

class FintechClient:

    RETRYABLE_STATUS_CODES = {
        429,
        500,
        502,
        503,
        504,
    }

    def __init__(
        self,
        config: Settings = settings,
    ) -> None:
        headers = {
            "Accept": "application/json",
            "content-Type": "application/json",
        }

        if config.FINTECH_API_TOKEN:
            headers["Authorization"] = (
                f"Bearer {config.FINTECH_API_TOKEN}"
            )

        self.config = config

        self.client = httpx.AsyncClient(
            base_url=config.FINTECH_API_BASE_URL.rstrip("/"),
            headers=headers,
            timeout=httpx.Timeout(
                config.FINTECH_API_TIMEOUT
            ),
        )

    async def __aenter__(self):
        return self

    async def __aexit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ) -> None:
        await self.close()

    async def close(self) -> None:
        await self.client.aclose()

    async def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
        return await self.request(
            method="GET",
            path=path,
            params=params,
        )

    async def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None
    ) -> Any:
        max_retries = self.config.FINTECH_API_MAX_RETRIES
        retry_delay = self.config.FINTECH_API_RETRY_DELAY

        for attempt in range(max_retries + 1):
            try:
                response = await self.client.request(
                    method=method,
                    url=path,
                    params=params,
                )

            except httpx.TimeooutException as exc:
                if attempt < max_retries:
                    await asyncio.sleep(
                        retry_delay * (2 ** attempt) 
                    )
                    continue

                raise FintechAPIConnectionError(
                    "The fintech API request timed out."
                ) from exc

            except httpx.RequestError as exc:
                if attempt < max_retries:
                    await asyncio.sleep(
                        retry_delay * (2 ** attempt)
                    )
                    continue

                raise FintechAPIConnectionError(
                    "Could not connect to the fintech API."
                ) from exc 

            if response.status_code in self.RETRYABLE_STATUS_CODES:
                if attempt < max_retries:
                    await asyncio.sleep(
                        retry_delay * (2 ** attempt)
                    )
                    continue

            if response.status_code in {401, 403}:
                raise FintechAPIAuthenticationError(
                    "Fintech API Authentication failed."
                )

            if response.is_error:
                raise FintechAPIRequestError(
                    f"Fintech API returned HTTP "
                    F"{response.status_code}."
                )

            try:
                return json.loads(
                    response.text,
                    parse_float=Decimal,
                )

            except (json.JSONDecodeError, ValueError) as exc:
                raise FintechAPIResponseError(
                    "Fintech API returned invalid JSON."
                ) from exc

        raise FintechAPIConnectionError(
            "Fintech API request failed after retries."
        )