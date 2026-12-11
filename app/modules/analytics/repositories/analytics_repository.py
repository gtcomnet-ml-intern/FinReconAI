from collections.abc import AsyncIterator
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.financial_data.models.transaction import FinancialTransaction


class AnalyticsRepository:
    """
    Retrieves persisted transactions for financial analytics.

    This repository is read-only and does not commit or modify records.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_transactions_for_period(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
    ) -> list[FinancialTransaction]:

        statement = (
            select(FinancialTransaction)
            .where(
                FinancialTransaction.account_id == account_id,
                FinancialTransaction.created_at >= period.start_at,
                FinancialTransaction.created_at < period.end_at,
            )
            .order_by(
                FinancialTransaction.created_at.asc(),
                FinancialTransaction.id.asc(),
            )
        )

        result = await self.session.scalars(statement)

        return list(result.all())

    async def iter_transactions_for_period(
        self,
        *,
        account_id: UUID,
        period: AnalyticsPeriod,
        batch_size: int = 1000,
    ) -> AsyncIterator[FinancialTransaction]:
        """
        Streams transactions for an account and period.

        Transactions are retrieved incrementally instead of loading
        the entire result set into application memory.
        """

        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size < 1
        ):
            raise ValueError("batch_size must be a positive integer")

        statement = (
            select(FinancialTransaction)
            .where(
                FinancialTransaction.account_id == account_id,
                FinancialTransaction.created_at >= period.start_at,
                FinancialTransaction.created_at < period.end_at,
            )
            .order_by(
                FinancialTransaction.created_at.asc(),
                FinancialTransaction.id.asc(),
            )
            .execution_options(yield_per=batch_size) 
        )

        result = await self.session.stream_scalars(statement)

        try:
            async for transaction in result:
                yield transaction
        finally:
            await result.close()