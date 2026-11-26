import httpx
import pytest
import respx

from app.core.config import settings
from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.integration.clients.fintech_client import FintechClient
from app.modules.integration.clients.transaction_client import (
    TransactionAPIClient,
)
from app.modules.integration.services.transaction_ingestion import (
    TransactionIngestionService,
)

@pytest.mark.asyncio
async def test_complete_transaction_ingestion_pipeline():
    config = settings.model_copy(
        update={
            "FINTECH_API_BASE_URL": "https://fintech.test",
            "FINTECH_TRANSACTIONS_PATH": "/api/v1/transactions",
            "FINTECH_API_TOKEN": "test_token",
            "FINTECH_API_MAX_RETRIES": 0,
            "FINTECH_API_PAGE_SIZE": 100,
        }
    )

    payload = {
        "data": [
            {
                "id": "00000000-0000-4000-8000-000000000001",
                "account_id": "00000000-0000-4000-8000-000000000002",
                "reference": "TXN-001",
                "amount": "50000.00",
                "currency": "NGN",
                "transaction_type": "CREDIT",
                "status": "SUCCESSFUL",
                "description": "Customer payment",
                "created_at": "2026-10-15T10:30:00Z",
                "updated_at": "2026-10-15T10:35:00Z",
            }
        ],
        "meta": {
            "page": 1,
            "total_pages": 1,
        },
    }

    with respx.mock(
        base_url="https://fintech.test"
    ) as router:

        route = router.get(
            "/api/v1/transactions"
        ).mock(
            return_value=httpx.Response(
                200,
                json=payload,
            )
        )

        async with FintechClient(config) as fintech_client:

            transaction_client = TransactionAPIClient(
                fintech_client=fintech_client,
                config=config,
            )

            ingestion_service = TransactionIngestionService(
                transaction_client=transaction_client
            )

            transactions = [
                transaction
                async for transaction in (
                    ingestion_service.iter_normalized_transactions()
                )
            ]

        assert route.called
        assert len(transactions) == 1

        transaction = transactions[0]

        assert isinstance(transaction, Transaction)
        assert transaction.reference == "TXN-001"
        assert str(transaction.amount) == "50000.00"
        assert transaction.currency == "NGN"
        assert transaction.transaction_type == "CREDIT"
        assert transaction.status == "SUCCESSFUL"
        assert transaction.created_at.isoformat() == (
            "2026-10-15T10:30:00+00:00"
        )