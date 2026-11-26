from datetime import timezone

from app.modules.financial_data.schemas.transaction import Transaction
from app.modules.integration.schemas.transaction import FintechTransaction

class TransactionNormalizer:

    @staticmethod
    def normalize(
        transaction: FintechTransaction,
    ) -> Transaction:
        if (
            transaction.created_at.tzinfo is None
            or transaction.created_at.utcoffset() is None
            or transaction.updated_at.tzinfo is None
            or transaction.updated_at.utcoffset() is None 
        ):
            raise ValueError(
                "Transaction timestamps must include timezone information."
            )
        
        return Transaction(
            id=transaction.id,
            account_id=transaction.account_id,
            reference=transaction.reference,
            amount=transaction.amount,
            currency=transaction.currency,
            transaction_type=transaction.transaction_type,
            status=transaction.status.upper(),
            description=transaction.description,
            created_at=transaction.created_at.astimezone(timezone.utc),
            updated_at=transaction.updated_at.astimezone(timezone.utc),
        )