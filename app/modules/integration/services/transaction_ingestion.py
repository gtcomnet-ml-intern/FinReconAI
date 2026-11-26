from collections.abc import AsyncIterator
from datetime import date
from uuid import UUID

from app.modules.financial_data.normalizers.transaction import (
    TransactionNormalizer,
)
from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.integration.clients.transaction_client import (
    TransactionAPIClient,
)

class TransactionIngestionService:

    def __init__(
        self,
        transaction_client: TransactionAPIClient,
    ) -> None:
        self.transaction_client = transaction_client

    async def iter_normalized_transactions(
        self,
        account_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> AsyncIterator[Transaction]:

        async for upstream_transaction in (
            self.transaction_client.iter_transactions(
                account_id=str(account_id) if account_id else None,
                start_date=start_date,
                end_date=end_date,
            )
        ):
            yield TransactionNormalizer.normalize(
                upstream_transaction
            )