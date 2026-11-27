from decimal import Decimal
from uuid import uuid4
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.modules.financial_data.models import FinancialTransaction

@pytest.mark.asyncio
async def test_can_persist_financial_transaction(db_session):
    transaction = FinancialTransaction(
        account_id=uuid4(),
        source_system="fintech_app",
        source_transaction_id=uuid4(),
        reference="TXN-001",
        amount=Decimal("50000.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESSFUL",
        description="Customer payment",
        created_at=datetime.fromisoformat("2026-10-15T10:30:00+00:00"),
        updated_at=datetime.fromisoformat("2026-10-15T10:35:00+00:00"),
    )

    db_session.add(transaction)
    await db_session.commit()

    result = await db_session.execute(
        select(FinancialTransaction).where(
            FinancialTransaction.id == transaction.id 
        )
    )

    saved_transaction = result.scalar_one()

    assert saved_transaction.account_id == transaction.account_id
    assert saved_transaction.amount == Decimal("50000.00")
    assert saved_transaction.currency == "NGN"
    assert saved_transaction.transaction_type == "CREDIT"
    assert saved_transaction.source_system == "fintech_app"
    assert saved_transaction.ingested_at is not None

@pytest.mark.asyncio
async def test_rejects_duplicate_source_transaction_for_same_account(
    db_session,
):
    account_id = uuid4()
    source_transaction_id = uuid4()

    transaction = FinancialTransaction(
        account_id=account_id,
        source_system="fintech_app",
        source_transaction_id=source_transaction_id,
        reference="TXN-002",
        amount=Decimal("10000.00"),
        currency="NGN",
        transaction_type="DEBIT",
        status="SUCCESSFUL",
        created_at=datetime.fromisoformat("2026-10-15T10:30:00+00:00"),
        updated_at=datetime.fromisoformat("2026-10-15T10:35:00+00:00"),
    )

    db_session.add(transaction)
    await db_session.commit()

    duplicate = FinancialTransaction(
        account_id=account_id,
        source_system="fintech_app",
        source_transaction_id=source_transaction_id,
        reference="TXN-002",
        amount=Decimal("10000.00"),
        currency="NGN",
        transaction_type="DEBIT",
        status="SUCCESSFUL",
        created_at=datetime.fromisoformat("2026-10-15T10:30:00+00:00"),
        updated_at=datetime.fromisoformat("2026-10-15T10:35:00+00:00"),
    )

    db_session.add(duplicate)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()