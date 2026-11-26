from collections.abc import AsyncIterator
from datetime import date, datetime
from typing import Any
from uuid import UUID


from pydantic import ValidationError

from app.core.config import Settings, settings
from app.modules.integration.clients.fintech_client import FintechClient
from app.modules.integration.exceptions import FintechAPIResponseError
from app.modules.integration.schemas.transaction import FintechTransaction


class TransactionAPIClient:

    def __init__(
        self,
        fintech_client: FintechClient,
        config: Settings = settings,
    ) -> None:
        self.fintech_client = fintech_client
        self.config = config

    @staticmethod
    def _validate_date_range(
        start_date: date | None,
        end_date: date | None,
    ) -> None:
        for field_name, value in (
            ("start_date", start_date),
            ("end_date", end_date),
        ):
            if value is not None and (
                not isinstance(value, date)
                or isinstance(value, datetime)
            ):
                raise ValueError(
                    f"{field_name} must be a date object."
                )
        if (
            start_date is not None
            and end_date is not None
            and start_date > end_date
        ):
            raise ValueError(
                "Start date cannot be after end date."
            )

    async def get_transactions(
        self,
        account_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        page: int = 1,
        per_page: int | None = None,
    ) -> tuple[list[FintechTransaction], dict[str, Any]]:
        if page < 1:
            raise ValueError("Page must be greater than zero.")

        page_size = (
            per_page
            if per_page is not None
            else self.config.FINTECH_API_PAGE_SIZE
        )

        if page_size < 1:
            raise ValueError("Page size must be greater than zero.")

        self._validate_date_range(start_date, end_date)
        
        
        params: dict[str, Any] = {
            "page": page,
            "per_page": page_size,
        }

        if account_id:
            params["account_id"] = account_id

        if start_date:
            params["start_date"] = start_date.isoformat()

        if end_date:
            params["end_date"] = end_date.isoformat()

        response = await self.fintech_client.get(
            self.config.FINTECH_TRANSACTIONS_PATH,
            params=params,
        )

        if not isinstance(response, dict):
            raise FintechAPIResponseError(
                "Excepted a transaction response object."
            )

        data = response.get("data")
        meta = response.get("meta", {})

        if not isinstance(data, list):
            raise FintechAPIResponseError(
                "Transaction response must contain a data list."
            )

        if not isinstance(meta, dict):
            raise FintechAPIResponseError(
                "Transaction pagination metadata must be an object."
            )

        try:
            transactions = [
                FintechTransaction.model_validate(item)
                for item in data
            ]

        except ValidationError as exc:
            raise FintechAPIResponseError(
                "One or more transactions have an invalid structure."
            ) from exc

        return transactions, meta

    async def iter_transactions(
        self,
        account_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> AsyncIterator[FintechTransaction]:
        
        page = 1
        max_pages = self.config.FINTECH_API_MAX_PAGES

        seen_transactions: dict[UUID, FintechTransaction] = {}
        seen_page_signatures: set[tuple[UUID, ...]] = set()

        expected_total_pages: int | None = None

        while True:
            if page > max_pages:
                raise FintechAPIResponseError(
                    "Maximum transaction pagination limit exceeded."
                )
            
            transactions, meta = await self.get_transactions(
                account_id=account_id,
                start_date=start_date,
                end_date=end_date,
                page=page,
            )

            reported_page = meta.get("page")

            if reported_page is not None:
                if(
                    isinstance(reported_page, bool)
                    or not isinstance(reported_page, int)
                    or reported_page != page
                ):
                    raise FintechAPIResponseError(
                        "Unexpected pagination page number."
                    )

            total_pages = meta.get("total_pages")

            if total_pages is not None:
                if (
                    isinstance(total_pages, bool)
                    or not isinstance(total_pages, int)
                    or total_pages < 0
                ):
                    raise FintechAPIResponseError(
                        "Invalid total_pages pagination metadata."
                    )

                if total_pages > max_pages:
                    raise FintechAPIResponseError(
                        "Reported total pages exceed the configured limit."
                    )

                if transactions and total_pages == 0:
                    raise FintechAPIResponseError(
                        "Non-empty transaction page cannot report zero total pages."
                    )

                if total_pages != 0 and total_pages < page:
                    raise FintechAPIResponseError(
                        "Reported total pages cannot be less than the current page."
                    )
                
                if expected_total_pages is None:
                    expected_total_pages = total_pages

                elif total_pages != expected_total_pages:
                    raise FintechAPIResponseError(
                        "Inconsistent total_pages metadata across requests."
                    )

            if not transactions:
                break

            page_signature = tuple(
                sorted(transaction.id for transaction in transactions)
            )

            if page_signature in seen_page_signatures:
                raise FintechAPIResponseError(
                    "The fintech API returned a repeated transaction page."
                )

            seen_page_signatures.add(page_signature)

            for transaction in transactions:
                existing = seen_transactions.get(transaction.id)

                if existing is not None:
                    if existing != transaction:
                        raise FintechAPIResponseError(
                            "Conflicting duplicate transaction detected"
                        )

                    continue

                seen_transactions[transaction.id] = transaction
                yield transaction

            if total_pages is not None and page >= total_pages:
                break

            page += 1

    