from datetime import datetime, timezone

import pytest

from app.modules.financial_data.normalizers.transaction import (
    TransactionNormalizer,
)

def test_normalize_transaction(sample_transaction):
    result = TransactionNormalizer.normalize(sample_transaction)

    assert result.id == sample_transaction.id
    assert result.account_id == sample_transaction.account_id
    assert result.reference == "TXN-001"
    assert result.amount == sample_transaction.amount
    assert result.currency == "NGN"
    assert result.transaction_type == "CREDIT"
    assert result.status == "SUCCESSFUL"

def test_normalizer_converts_timestamp_to_utc(sample_transaction):
    result = TransactionNormalizer.normalize(sample_transaction)

    assert result.created_at.tzinfo == timezone.utc
    assert result.updated_at.tzinfo == timezone.utc

def test_normalizer_rejects_naive_timestamp(sample_transaction):
    invalid_transaction = sample_transaction.model_copy(
        update={
            "created_at": datetime(2026, 10, 15, 10, 30),
        }
    )

    with pytest.raises(ValueError, match="timezone"):
        TransactionNormalizer.normalize(invalid_transaction)

        