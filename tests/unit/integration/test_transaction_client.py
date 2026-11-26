from datetime import date, datetime
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

from app.core.config import settings
from app.modules.integration.clients.transaction_client import (
    TransactionAPIClient,
)
from app.modules.integration.exceptions import FintechAPIResponseError

@pytest.fixture
def fintech_client():
    return AsyncMock()

@pytest.fixture
def transaction_client(fintech_client):
    config = settings.model_copy(
        update={
            "FINTECH_TRANSACTIONS_PATH": "/api/v1/transactions",
            "FINTECH_API_PAGE_SIZE": 100,
        }
    )

    return TransactionAPIClient(
        fintech_client=fintech_client,
        config=config,
    )

@pytest.mark.asyncio
async def test_get_transactions_returns_valid_transactions(
    fintech_client,
    transaction_client,
):
    fintech_client.get.return_value = {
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
                "updated_at": "2026-10-15T10:35:00z",
            }
        ],
        "meta": {
            "page": 1,
            "total_pages": 1,
        }
    }

    transactions, meta = await transaction_client.get_transactions()

    assert len(transactions) == 1
    assert transactions[0].reference == "TXN-001"
    assert transactions[0].amount == 50000
    assert meta["total_pages"] == 1

@pytest.mark.asyncio
async def test_get_transactions_passes_query_parameters(
    fintech_client,
    transaction_client,
):
    fintech_client.get.return_value = {
        "data": [],
        "meta": {"page": 1, "total_pages": 1},
    }

    await transaction_client.get_transactions(
        account_id="account-123",
        start_date=date(2026, 10, 1),
        end_date=date(2026, 10, 31),
        page=2,
    )

    fintech_client.get.assert_awaited_once_with(
        "/api/v1/transactions",
        params={
            "page": 2,
            "per_page": 100,
            "account_id": "account-123",
            "start_date": "2026-10-01",
            "end_date": "2026-10-31",
        },
    )

@pytest.mark.asyncio
async def test_get_transactions_rejects_invalid_response(
    fintech_client,
    transaction_client,
):
    fintech_client.get.return_value = {
        "data": "not-a-list",
        "meta": {},
    }

    with pytest.raises(FintechAPIResponseError):
        await transaction_client.get_transactions()

@pytest.mark.asyncio
async def test_iter_transactions_fetches_multiple_pages(
    fintech_client,
    transaction_client,
    sample_transaction,
):
    fintech_client.get.side_effect = [
        {
            "data": [sample_transaction.model_dump(mode="json")],
            "meta": {"page": 1, "total_pages": 2},
        },
        {
            "data": [],
            "meta": {"page": 2, "total_pages": 2},
        },
    ]

    transactions = [
        transaction
        async for transaction in transaction_client.iter_transactions()
    ]

    assert len(transactions) == 1
    assert transactions[0].id == UUID(
        "00000000-0000-4000-8000-000000000001"
    )
    assert fintech_client.get.await_count == 2

@pytest.mark.asyncio
async def test_iter_transactions_rejects_repeated_pages(
    fintech_client,
    transaction_client,
    sample_transaction,
):
    payload_page_1 = {
        "data": [
            sample_transaction.model_dump(mode="json")
        ],
        "meta": {
            "page": 1,
            "total_pages": 3,
        },
    }

    payload_page_2 = {
        "data": [
            sample_transaction.model_dump(mode="json")
        ],
        "meta": {
            "page": 2,
            "total_pages": 3,
        },
    }

    fintech_client.get.side_effect = [
        payload_page_1,
        payload_page_2,
    ]

    iterator = transaction_client.iter_transactions()

    first = await anext(iterator)

    assert first.reference == "TXN-001"

    with pytest.raises(
        FintechAPIResponseError,
        match="repeated",
    ):
        await anext(iterator)


@pytest.mark.asyncio
async def test_iter_transactions_rejects_excessive_pages(
    fintech_client,
):
    config = settings.model_copy(
        update={
            "FINTECH_API_MAX_PAGES": 2,
            "FINTECH_API_PAGE_SIZE": 100,
        }
    )

    client = TransactionAPIClient(
        fintech_client=fintech_client,
        config=config,
    )

    fintech_client.get.return_value = {
        "data": [],
        "meta": {
            "page": 1,
            "total_pages": 3,
        },
    }

    with pytest.raises(
        FintechAPIResponseError,
        match="configured limit",
    ):
        async for _ in client.iter_transactions():
            pass

@pytest.mark.asyncio
async def test_iter_transactions_skips_duplicate_records(
    fintech_client,
    transaction_client,
    sample_transaction,
):
    first_transaction = sample_transaction

    second_transaction = sample_transaction.model_copy(
        update={
            "id": UUID("00000000-0000-4000-8000-000000000003"),
            "reference": "TXN-002",
        }
    )

    fintech_client.get.side_effect = [
        {
            "data": [
                first_transaction.model_dump(mode="json"),
            ],
            "meta": {"page": 1, "total_pages": 2},
        },
        {
            "data": [
                first_transaction.model_dump(mode="json"),
                second_transaction.model_dump(mode="json"),
            ],
            "meta": {"page": 2, "total_pages": 2},
        },
    ]

    transactions = [
        transaction
        async for transaction in transaction_client.iter_transactions()
    ]

    assert len(transactions) == 2
    assert {transaction.reference for transaction in transactions} == {
        "TXN-001",
        "TXN-002",
    }

@pytest.mark.asyncio
async def test_get_transactions_accepts_equal_date_range(
    fintech_client,
    transaction_client,
    sample_transaction,
):
    requested_date = date(2026, 10, 15)

    fintech_client.get.return_value = {
        "data": [sample_transaction.model_dump(mode="json")],
        "meta": {"page": 1, "total_pages": 1},
    }

    transactions, _ = await transaction_client.get_transactions(
        start_date=requested_date,
        end_date=requested_date,
    )

    assert len(transactions) == 1

    fintech_client.get.assert_awaited_once()

    _, kwargs = fintech_client.get.await_args

    assert kwargs["params"]["start_date"] == "2026-10-15"
    assert kwargs["params"]["end_date"] == "2026-10-15"

@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("start_date", "end_date"),
    [
        ("2026-10-01", date(2026, 10, 15)),
        (date(2026, 10, 1), "206-10-15"),
        (datetime(2026, 10, 1), date(2026, 10, 15)),
        (date(2026, 10, 1), datetime(2026, 10, 15)),
    ],
)
async def test_get_transactions_rejects_invalid_date_types(
    fintech_client,
    transaction_client,
    start_date,
    end_date,
):
    with pytest.raises(ValueError):
        await transaction_client.get_transactions(
            start_date=start_date,
            end_date=end_date,
        )

    fintech_client.get.assert_not_awaited()

@pytest.mark.asyncio
async def test_get_transactions_rejects_start_date_after_end_date(
    fintech_client,
    transaction_client,
):
    with pytest.raises(
        ValueError,
        match="Start date cannot be after end date",
    ):
        await transaction_client.get_transactions(
            start_date=date(2026, 10, 20),
            end_date=date(2026, 10, 15),
        )

    fintech_client.get.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_transactions_accepts_start_date_without_end_date(
    fintech_client,
    transaction_client,
):
    fintech_client.get.return_value = {
        "data": [],
        "meta": {"page": 1, "total_pages": 0},
    }

    await transaction_client.get_transactions(
        start_date=date(2026, 10, 1),
    )

    _, kwargs = fintech_client.get.await_args

    assert kwargs["params"]["start_date"] == "2026-10-01"
    assert "end_date" not in kwargs["params"]

@pytest.mark.asyncio
async def test_get_transactions_accepts_end_date_without_start_date(
    fintech_client,
    transaction_client,
):
    fintech_client.get.return_value = {
        "data": [],
        "meta": {"page": 1, "total_pages": 0},
    }

    await transaction_client.get_transactions(
        end_date=date(2026, 10, 15),
    )

    _, kwargs = fintech_client.get.await_args

    assert kwargs["params"]["end_date"] == "2026-10-15"
    assert "start_date" not in kwargs["params"]

@pytest.mark.asyncio
async def test_iter_transactions_handles_empty_first_page(
    fintech_client,
    transaction_client,
):
    fintech_client.get.return_value = {
        "data": [],
        "meta": {
            "page": 1,
            "total_pages": 0,
        },
    }

    transactions = [
        transaction
        async for transaction in transaction_client.iter_transactions()
    ]

    assert transactions == []
    fintech_client.get.assert_awaited_once()

@pytest.mark.asyncio
async def test_iter_transactions_handles_missing_pagination_metadata(
    fintech_client,
    transaction_client,
    sample_transaction,
):
    fintech_client.get.side_effect = [
        {
            "data": [sample_transaction.model_dump(mode="json")],
        },
        {
            "data": [],
        },
    ]

    transactions = [
        transaction
        async for transaction in transaction_client.iter_transactions()
    ]

    assert len(transactions) == 1
    assert transactions[0].reference == "TXN-001"
    assert fintech_client.get.await_count == 2


@pytest.mark.asyncio
async def test_iter_transactions_preserves_date_filters_across_pages(
    fintech_client,
    transaction_client,
    sample_transaction,
):
    start_date = date(2026, 10, 1)
    end_date = date(2026, 10, 31)

    fintech_client.get.side_effect = [
        {
            "data": [sample_transaction.model_dump(mode="json")],
            "meta": {"page": 1, "total_pages": 2},
        },
        {
            "data": [],
            "meta": {"page": 2, "total_pages": 2},
        },
    ]

    transactions = [
        transaction
        async for transaction in transaction_client.iter_transactions(
            start_date=start_date,
            end_date=end_date,
        )
    ]

    assert len(transactions) == 1
    assert fintech_client.get.await_count == 2

    for call in fintech_client.get.await_args_list:
        params = call.kwargs["params"]

        assert params["start_date"] == "2026-10-01"
        assert params["end_date"] == "2026-10-31"

@pytest.mark.asyncio
async def test_iter_transactions_rejects_inconsistent_total_pages(
    fintech_client,
    transaction_client,
    sample_transaction,
):
    fintech_client.get.side_effect = [
        {
            "data": [
                sample_transaction.model_dump(mode="json"),
            ],
            "meta": {
                "page": 1,
                "total_pages": 3,
            },
        },
        {
            "data": [],
            "meta": {
                "page": 2,
                "total_pages": 2,
            },
        },
    ]

    iterator = transaction_client.iter_transactions()

    first = await anext(iterator)

    assert first.reference == "TXN-001"

    with pytest.raises(
        FintechAPIResponseError,
        match="Inconsistent total_pages metadata",
    ):
        await anext(iterator)