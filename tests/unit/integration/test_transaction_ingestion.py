from unittest.mock import AsyncMock

import pytest

from app.modules.integration.services.transaction_ingestion import (
    TransactionIngestionService,
)

@pytest.mark.asyncio
async def test_ingestion_service_normalizes_transactions(
    sample_transaction,
):
    class FakeTransactionClient:

        async def iter_transactions(self, **kwargs):
            yield sample_transaction

    service = TransactionIngestionService(
        transaction_client=FakeTransactionClient()
    )

    transactions = [
        transaction
        async for transaction in service.iter_normalized_transactions()
    ]

    assert len(transactions) == 1
    assert transactions[0].reference == "TXN-001"
    assert transactions[0].currency == "NGN"
    assert transactions[0].status == "SUCCESSFUL"

@pytest.mark.asyncio
async def test_ingestion_service_passes_account_filter(
    sample_transaction,
):
    class FakeTransactionClient:

        def __init__(self):
            self.received_arguments = None

        async def iter_transactions(self, **kwargs):
            self.received_arguments = kwargs
            yield sample_transaction

    fake_client = FakeTransactionClient()


    service = TransactionIngestionService(
        transaction_client=fake_client
    )

    async for _ in service.iter_normalized_transactions(
        account_id=sample_transaction.account_id,
    ):
        pass

    assert fake_client.received_arguments["account_id"] == str(
        sample_transaction.account_id
    )
