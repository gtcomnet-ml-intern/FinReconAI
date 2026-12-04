from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.modules.reconciliation.api.dependencies import (
    get_current_account_id,
)

@pytest.fixture
def test_account_id():
    return uuid4()


@pytest.fixture
def reconciliation_payload(test_account_id):
    now = datetime.now(timezone.utc).isoformat()

    source_id = uuid4()
    comparison_id = uuid4()

    def transaction(transaction_id, reference, amount):
        return {
            "id": str(transaction_id),
            "account_id": str(test_account_id),
            "reference": reference,
            "amount": str(Decimal(amount)),
            "currency": "NGN",
            "transaction_type": "CREDIT",
            "status": "SUCCESS",
            "description": None,
            "created_at": now,
            "updated_at": now,
        }

    return {
        "source_name": "fintech",
        "comparison_name": "bank_statement",
        "source_transactions": [
            transaction(source_id, "TXN-001", "5000.00")
        ],
        "comparison_transactions": [
            transaction(comparison_id, "TXN-001", "5000.00")
        ],
    }

@pytest.mark.asyncio
async def test_create_reconciliation(
    app,
    client,
    test_account_id,
    reconciliation_payload,
):
    app.dependency_overrides[get_current_account_id] = (
        lambda: test_account_id
    )

    try:
        response = await client.post(
            "/api/v1/reconciliations",
            json=reconciliation_payload,
        )

        assert response.status_code == 201

        body = response.json()

        assert body["account_id"] == str(test_account_id)
        assert body["source_name"] == "fintech"
        assert body["comparison_name"] == "bank_statement"
        assert body["summary"]["matched_count"] == 1
        assert len(body["matches"]) == 1

    finally:
        app.dependency_overrides.pop(
            get_current_account_id,
            None,
        )


@pytest.mark.asyncio
async def test_get_reconciliation(
    app,
    client,
    test_account_id,
    reconciliation_payload,
):
    app.dependency_overrides[get_current_account_id] = (
        lambda: test_account_id
    )

    try:
        create_response = await client.post(
            "/api/v1/reconciliations",
            json=reconciliation_payload,
        )

        assert create_response.status_code == 201

        reconciliation_id = create_response.json()["id"]

        response = await client.get(
            f"/api/v1/reconciliations/{reconciliation_id}"
        )

        assert response.status_code == 200
        assert response.json()["id"] == reconciliation_id

    finally:
        app.dependency_overrides.pop(
            get_current_account_id,
            None,
        )


@pytest.mark.asyncio
async def test_account_cannot_retrieve_another_accounts_run(
    app,
    client,
    test_account_id,
    reconciliation_payload,
):
    app.dependency_overrides[get_current_account_id] = (
        lambda: test_account_id
    )

    try:
        create_response = await client.post(
            "/api/v1/reconciliations",
            json=reconciliation_payload,
        )

        assert create_response.status_code == 201
        reconciliation_id = create_response.json()["id"]

        another_account_id = uuid4()

        app.dependency_overrides[get_current_account_id] = (
            lambda: another_account_id
        )

        response = await client.get(
            f"/api/v1/reconciliations/{reconciliation_id}"
        )

        assert response.status_code == 404

    finally:
        app.dependency_overrides.pop(
            get_current_account_id,
            None,
        )

@pytest.mark.asyncio
async def test_create_reconciliation_rejects_wrong_account_transactions(
    app,
    client,
    test_account_id,
    reconciliation_payload,
):
    app.dependency_overrides[get_current_account_id] = (
        lambda: test_account_id
    )

    try:
        reconciliation_payload["source_transactions"][0][
            "account_id"
        ] = str(uuid4())

        response = await client.post(
            "/api/v1/reconciliations",
            json=reconciliation_payload,
        )

        assert response.status_code == 422

    finally:
        app.dependency_overrides.pop(
            get_current_account_id,
            None,
        )