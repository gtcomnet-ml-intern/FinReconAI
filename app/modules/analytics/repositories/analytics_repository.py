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