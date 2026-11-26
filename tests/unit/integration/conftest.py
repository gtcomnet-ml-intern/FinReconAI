from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import pytest

from app.modules.integration.schemas.transaction import FintechTransaction

@pytest.fixture
def sample_transaction() -> FintechTransaction:
    return FintechTransaction(
        id=UUID("00000000-0000-4000-8000-000000000001"),
        account_id=UUID("00000000-0000-4000-8000-000000000002"),
        reference="TXN-001",
        amount=Decimal("50000.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESSFUL",
        description="Customer payment",
        created_at=datetime(
            2026, 10, 15, 10, 35,
            tzinfo=timezone.utc,
        ),
        updated_at=datetime(
            2026, 10, 15, 10, 35,
            tzinfo=timezone.utc,
        ),
    )