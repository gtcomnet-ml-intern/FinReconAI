import asyncio
import gc
import time
import tracemalloc

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from app.modules.analytics.enums import PeriodGranularity
from app.modules.analytics.schemas.period import AnalyticsPeriod
from app.modules.analytics.services.time_series import (
    TimeSeriesAnalyticsService,
)

ACCOUNT_ID = UUID("11111111-1111-4111-8111-111111111111")

PERIOD = AnalyticsPeriod(
    start_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    end_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
)

def generate_transactions(count: int):
    start = PERIOD.start_at

    for index in range(count):
        yield type(
            "TransactionRecord",
            (),
            {
                "id": UUID(int=index + 1),
                "account_id": ACCOUNT_ID,
                "amount": Decimal("100.25"),
                "currency": "NGN",
                "transaction_type": (
                    "CREDIT" if index % 2 == 0 else "DEBIT"
                ),
                "status": "SUCCESSFUL",
                "created_at": start + timedelta(
                    seconds=index % (365 * 24 * 60 * 60)
                ),
            },
        )()

async def async_transaction_stream(count: int):
    for transaction in generate_transactions(count):
        yield transaction

def benchmark_materialized(service, count: int):
    gc.collect()
    tracemalloc.start()

    started = time.perf_counter()

    transactions = list(generate_transactions(count))

    result = service.aggregate(
        account_id=ACCOUNT_ID,
        period=PERIOD,
        transactions=transactions,
        granularity=PeriodGranularity.MONTHLY,
    )

    elapsed = time.perf_counter() - started
    _, peak_memory = tracemalloc.get_traced_memory()

    tracemalloc.stop()

    return elapsed, peak_memory, result

async def benchmark_streaming(service, count: int):
    gc.collect()
    tracemalloc.start()

    started = time.perf_counter()

    result = await service.aggregate_stream(
        account_id=ACCOUNT_ID,
        period=PERIOD,
        transactions=async_transaction_stream(count),
        granularity=PeriodGranularity.MONTHLY,
    )

    elapsed = time.perf_counter() - started
    _, peak_memory = tracemalloc.get_traced_memory()

    tracemalloc.stop()

    return elapsed, peak_memory, result

async def main():
    service = TimeSeriesAnalyticsService()

    for count in (1_000, 10_000, 50_000, 100_000):
        print(f"\nTransactions: {count:,}")

        materialized_time, materialized_memory, materialized_result = (
            benchmark_materialized(service, count)
        )

        streaming_time, streaming_memory, streaming_result = (
            await benchmark_streaming(service, count)
        )

        assert materialized_result == streaming_result

        print(
            f"Materialized: {materialized_time:.3f}s | "
            f"{materialized_memory / 1024 / 1024:.2f} MB"
        )

        print(
            f"Streaming:    {streaming_time:.3f}s | "
            f"{streaming_memory / 1024 / 1024:.2f} MB"
        )

        if materialized_memory:
            reduction = (
                1 - streaming_memory / materialized_memory
            ) * 100

            print(f"Peak memory reduction: {reduction:.2f}%")

if __name__ == "__main__":
    asyncio.run(main())