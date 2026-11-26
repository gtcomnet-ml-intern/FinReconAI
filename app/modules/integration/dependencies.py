from collections.abc import AsyncIterator

from fastapi import Depends

from app.modules.integration.clients.fintech_client import FintechClient
from app.modules.integration.clients.transaction_client import (
    TransactionAPIClient,
)
from app.modules.integration.services.transaction_ingestion import (
    TransactionIngestionService,
)

async def get_fintech_client() -> AsyncIterator[FintechClient]:
    async with FintechClient() as client:
        yield client


def get_transaction_client(
    fintech_client: FintechClient = Depends(get_fintech_client),
) -> TransactionAPIClient:
    return TransactionAPIClient(
        fintech_client=fintech_client,
    )

def get_transaction_ingestion_service(
    transaction_client: TransactionAPIClient = Depends(
        get_transaction_client
    ),
) -> TransactionIngestionService:
    return TransactionIngestionService(
        transaction_client=transaction_client,
    )