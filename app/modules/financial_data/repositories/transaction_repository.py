from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.financial_data.models import FinancialTransaction
from app.modules.financial_data.schemas.transaction import Transaction

class TransactionRepository:
        def __init__(self, session: AsyncSession):
            self.session = session

        async def create(
            self,
            transaction: Transaction,
            source_system: str,
        ) -> FinancialTransaction:
            db_transaction = FinancialTransaction(
                account_id=transaction.account_id,
                source_system=source_system,
                source_transaction_id=transaction.id,
                reference=transaction.reference,
                amount=transaction.amount,
                currency=transaction.currency,
                transaction_type=transaction.transaction_type,
                status=transaction.status,
                description=transaction.description,
                created_at=transaction.created_at,
                updated_at=transaction.updated_at,
            )

            self.session.add(db_transaction)
            await self.session.flush()

            return db_transaction

        async def get_by_id(
            self,
            account_id: UUID,
            transaction_id: UUID,
        ) -> FinancialTransaction | None:
            statement = select(FinancialTransaction).where(
                FinancialTransaction.id == transaction_id,
                FinancialTransaction.account_id == account_id,
            )

            result = await self.session.execute(statement)

            return result.scalar_one_or_none()

        async def get_by_source_id(
            self,
            account_id: UUID,
            source_system: str,
            source_transaction_id: UUID,
        ) -> FinancialTransaction | None:
            statement = select(FinancialTransaction).where(
                FinancialTransaction.account_id == account_id,
                FinancialTransaction.source_system == source_system,
                FinancialTransaction.source_transaction_id == source_transaction_id,
            )

            result = await self.session.execute(statement)

            return result.scalar_one_or_none()

        async def list_by_account(
            self,
            account_id: UUID,
            start_date: datetime | None = None,
            end_date: datetime | None = None,
            limit: int = 100,
            offset: int = 0,
        ) -> list[FinancialTransaction]:
            if limit < 1:
                raise ValueError("Limit must be greater than zero.")

            if offset < 0:
                raise ValueError("Offset cannot be negative.")

            self._validate_datetime(start_date, "start_date")
            self._validate_datetime(end_date, "end_date")

            if (
                start_date is not None
                and end_date is not None
                and start_date > end_date
            ):
                raise ValueError("start_date cannot be after end_date.")

            statement = select(FinancialTransaction).where(
                FinancialTransaction.account_id == account_id,
            )

            if start_date is not None:
                statement = statement.where(
                    FinancialTransaction.created_at >= start_date
                )

            if end_date is not None:
                statement = statement.where(
                    FinancialTransaction.created_at <= end_date
                )

            statement = (
                statement
                .order_by(
                    FinancialTransaction.created_at.desc(),
                    FinancialTransaction.id,
                )
                .offset(offset)
                .limit(limit)
            )

            result = await self.session.execute(statement)

            return list(result.scalars().all())

        async def upsert_many(
            self,
            transactions: Sequence[Transaction],
            source_system: str,
        ) -> int:
            if not transactions:
                return 0

            if not source_system.strip():
                raise ValueError("source_system cannot be empty.")

            values = [
                {
                    "account_id": transaction.account_id,
                    "source_system": source_system,
                    "source_transaction_id": transaction.id,
                    "reference": transaction.reference,
                    "amount": transaction.amount,
                    "currency": transaction.currency,
                    "transaction_type": transaction.transaction_type,
                    "status": transaction.status,
                    "description": transaction.description,
                    "created_at": transaction.created_at,
                    "updated_at": transaction.updated_at,
                }
                for transaction in transactions 
            ]

            # PostgreSQL cannot update the same conflicting row twice
            # within a single INSERT statement. Reject duplicate keys
            # in the incoming batch before executing the upsert.
            keys = [
                (
                    value["source_system"],
                    value["account_id"],
                    value["source_transaction_id"],
                )
                for value in values
            ]

            if len(keys) != len(set(keys)):
                raise ValueError(
                    "The batch contains duplicate source transaction identities."
                )

            statement = insert(FinancialTransaction).values(values)

            update_values = {
                "reference": statement.excluded.reference,
                "amount": statement.excluded.amount,
                "currency": statement.excluded.currency,
                "transaction_type": statement.excluded.transaction_type,
                "status": statement.excluded.status,
                "description": statement.excluded.description,
                "created_at": statement.excluded.created_at,
                "updated_at": statement.excluded.updated_at,
            }

            statement = statement.on_conflict_do_update(
                constraint="uq_financial_transactions_source_identity",
                set_=update_values,
                where=(
                    statement.excluded.updated_at
                    > FinancialTransaction.updated_at
                ),
            )

            result = await self.session.execute(statement)

            return result.rowcount or 0


        @staticmethod
        def _validate_datetime(
            value: datetime | None,
            field_name: str,
        ) -> None:
            if value is None:
                return

            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(
                    f"{field_name} must include timezone information."
                )