from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.financial_data.repositories import TransactionRepository
from app.modules.financial_data.services import TransactionPersistenceService
from app.modules.integration.dependencies import (
    get_transaction_ingestion_service,
)
from app.modules.integration.services.transaction_ingestion import (
    TransactionIngestionService,
)

def get_transaction_repository(
    session: AsyncSession = Depends(get_db_session),
) -> TransactionRepository:
    return TransactionRepository(session=session)

def get_transaction_persistence_service(
    repository: TransactionRepository = Depends(
        get_transaction_repository
    ),
    ingestion_service: TransactionIngestionService = Depends(
        get_transaction_ingestion_service
    ),
) -> TransactionPersistenceService:
    return TransactionPersistenceService(
        repository=repository,
        ingestion_service=ingestion_service,
    )