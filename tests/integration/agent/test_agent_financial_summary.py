from datetime import datetime, timezone
from decimal import Decimal
import json
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from app.modules.agent.domain.context import AgentExecutionContext
from app.modules.agent.domain.messages import AgentMessage
from app.modules.agent.domain.tool_call import AgentToolCall
from app.modules.agent.providers.base import BaseLLMProvider
from app.modules.agent.schemas.agent_request import AgentRequest
from app.modules.agent.services.agent_orchestrator import AgentOrchestrator
from app.modules.agent.services.message_builder import AgentMessageBuilder
from app.modules.agent.tools.executor import FinancialToolExecutor
from app.modules.agent.tools.financial import FinancialSummaryTool
from app.modules.agent.tools.financial.comparison import FinancialPeriodComparisonTool
from app.modules.agent.tools.financial.time_series import FinancialTimeSeriesTool
from app.modules.agent.tools.registry import FinancialToolRegistry


from app.modules.analytics.repositories.analytics_repository import (
    AnalyticsRepository,
)
from app.modules.analytics.services.financial_aggregation import (
    FinancialAggregationService,
)
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)
from app.modules.analytics.services.period_comparison import FinancialPeriodComparisonService
from app.modules.analytics.services.time_series import (
    TimeSeriesAnalyticsService,
)
from app.modules.financial_data.models.transaction import (
    FinancialTransaction,
)

@pytest.mark.asyncio
async def test_agent_answers_financial_summary_using_persisted_transactions(
    db_session,
):

    # 1. Arrange: Create persisted financial transactions

    account_id = uuid4()

    transaction_1 = FinancialTransaction(
        account_id=account_id,
        source_system="fintech_app",
        source_transaction_id=uuid4(),
        reference="REF-001",
        amount=Decimal("50000.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESS",
        description="Customer payment",
        created_at=datetime(2026, 1, 10, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 10, tzinfo=timezone.utc),
    )

    transaction_2 = FinancialTransaction(
        account_id=account_id,
        source_system="fintech_app",
        source_transaction_id=uuid4(),
        reference="REF-002",
        amount=Decimal("15000.00"),
        currency="NGN",
        transaction_type="DEBIT",
        status="SUCCESS",
        description="Supplier payment",
        created_at=datetime(2026, 1, 15, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 15, tzinfo=timezone.utc),
    )

    db_session.add_all([transaction_1, transaction_2])
    await db_session.flush()


    # 2. Arrange: Build real analytics dependencies

    analytics_repository = AnalyticsRepository(db_session)

    aggregation_service = FinancialAggregationService()

    time_series_service = TimeSeriesAnalyticsService(
        aggregation_service=aggregation_service,
    )

    analytics_service = FinancialAnalyticsService(
        repository=analytics_repository,
        aggregation_service=aggregation_service,
        time_series_service=time_series_service,
        comparison_service=Mock(),
    )

    # 3. Arrange: Build the real financial tool registry

    registry = FinancialToolRegistry()

    registry.register(
        FinancialSummaryTool(analytics_service)
    )

    executor = FinancialToolExecutor(registry)

    # 4. Arrange: Mock only the LLM provider

    provider = AsyncMock(spec=BaseLLMProvider)

    start_at = datetime(
        2026, 1, 1, tzinfo=timezone.utc 
    )

    end_at = datetime(
        2026, 2, 1, tzinfo=timezone.utc 
    )

    summary_tool_call = AgentToolCall(
        call_id="call_summary_001",
        tool_name="get_financial_summary",
        arguments={
            "period": {
                "start_at": start_at.isoformat(),
                "end_at": end_at.isoformat(),
            }
        },
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(summary_tool_call,),
        ),
        AgentMessage(
            role="assistant",
            content=(
                "Your January financial summary shows "
                "NGN 50,000 in credits and NGN 15,000 "
                "in debits, giving a net movement of "
                "NGN 35,000"
            ),
        ),
    ]

    # 5. Arrange: Build the real orchestrator

    orchestrator = AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=AgentMessageBuilder(),
    )

    request = AgentRequest(
        question="Give me my financial summary for January 2026."
    )

    context = AgentExecutionContext(
        account_id=account_id,
    )

    # 6. Act: Execute the agent

    response = await orchestrator.run(
        request=request,
        context=context,
    )

    # 7. Assert: Verify the complete execution

    assert response.request_id == context.request_id
    assert response.tool_calls_used == 1
    assert response.iterations == 2


    assert "NGN 50,000" in response.answer 
    assert "NGN 15,000" in response.answer
    assert "NGN 35,000" in response.answer 

    assert provider.generate.await_count == 2


async def test_agent_cannot_access_another_accounts_transactions(
    db_session,
):
    # 1. Create two independent accounts.
    account_a = uuid4()
    account_b = uuid4()

    transaction_date = datetime(
        2026, 1, 10, tzinfo=timezone.utc 
    )

    transaction_a = FinancialTransaction(
        account_id=account_a,
        source_system="fintech_app",
        source_transaction_id=uuid4(),
        reference="ACCOUNT-A-001",
        amount=Decimal("50000.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESS",
        description="Account A payment",
        created_at=transaction_date,
        updated_at=transaction_date,
    )

    transaction_b = FinancialTransaction(
        account_id=account_b,
        source_system="fintech_app",
        source_transaction_id=uuid4(),
        reference="ACCOUNT-B-001",
        amount=Decimal("900000.00"),
        currency="NGN",
        transaction_type="CREDIT",
        status="SUCCESS",
        description="Account B payment",
        created_at=transaction_date,
        updated_at=transaction_date,
    )

    db_session.add_all([transaction_a, transaction_b])
    await db_session.flush()

    # 2. Build real analytics dependencies.
    analytics_repository = AnalyticsRepository(db_session)

    aggregation_service = FinancialAggregationService()

    time_series_service = TimeSeriesAnalyticsService(
        aggregation_service=aggregation_service,
    )

    analytics_service = FinancialAnalyticsService(
        repository=analytics_repository,
        aggregation_service=aggregation_service,
        time_series_service=time_series_service,
        comparison_service=Mock(),
    )

    # 3. Register the real financial summary tool.
    registry = FinancialToolRegistry()

    registry.register(
        FinancialSummaryTool(analytics_service)
    )

    executor = FinancialToolExecutor(registry)

    # 4. Mock the LLM provider.
    provider = AsyncMock(spec=BaseLLMProvider)

    tool_call = AgentToolCall(
        call_id="account_isolation_call",
        tool_name="get_financial_summary",
        arguments={
            "period": {
                "start_at": "2026-01-01T00:00:00+00:00",
                "end_at": "2026-02-01T00:00:00+00:00",
            }
        },
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(tool_call,),
        ),
        AgentMessage(
            role="assistant",
            content="Here is your january financial summary.",
        ),
    ]

    # 5. Build the real orchestrator.
    orchestrator = AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=AgentMessageBuilder(),
    )

    request = AgentRequest(
        question="Give me my January 2026 financial summary."
    )

    # Crucially, the trusted context identifies Account A.
    context = AgentExecutionContext(
        account_id=account_a,
    )

    # 6. Execute the agent.
    response = await orchestrator.run(
        request=request,
        context=context,
    )

    # 7. Inspect the actual tool result sent to the LLM.
    second_provider_call = provider.generate.await_args_list[1]

    messages = second_provider_call.kwargs["messages"]

    tool_messages = [
        message
        for message in messages
        if message.role == "tool"
    ]


    assert len(tool_messages) == 1

    tool_result = json.loads(tool_messages[0].content)

    assert tool_result["result"]["success"] is True

    serialized_tool_result = json.dumps(
        tool_result,
        ensure_ascii=False,
    )

    # Account A's transaction must be present.
    assert "50000.00" in serialized_tool_result

    # Account B's transaction must never be exposed.
    assert "900000.00" not in serialized_tool_result

    assert response.tool_calls_used == 1
    assert response.iterations == 2

@pytest.mark.asyncio
async def test_agent_returns_monthly_financial_time_series(
    db_session,
):
    account_id = uuid4()

    transaction_data = [
        ("2026-01-10", "50000.00", "CREDIT"),
        ("2026-01-20", "10000.00", "DEBIT"),
        ("2026-02-10", "80000.00", "CREDIT"),
        ("2026-02-20", "20000.00", "DEBIT"),
        ("2026-03-10", "100000.00", "CREDIT"),
        ("2026-03-20", "30000.00", "DEBIT"),
    ]

    transactions = []

    for date_value, amount, transaction_type in transaction_data:
        transaction_date = datetime.fromisoformat(
            date_value
        ).replace(tzinfo=timezone.utc)

        transactions.append(
            FinancialTransaction(
                account_id=account_id,
                source_system="fintech_app",
                source_transaction_id=uuid4(),
                reference=f"REF-{uuid4().hex[:10]}",
                amount=Decimal(amount),
                currency="NGN",
                transaction_type=transaction_type,
                status="SUCCESS",
                description="Integration test transaction",
                created_at=transaction_date,
                updated_at=transaction_date,
            )
        )

    db_session.add_all(transactions)
    await db_session.flush()

    # Build real analytics services.
    analytics_repository = AnalyticsRepository(db_session)

    aggregation_service = FinancialAggregationService()

    time_series_service = TimeSeriesAnalyticsService(
        aggregation_service=aggregation_service,
    )

    analytics_service = FinancialAnalyticsService(
        repository=analytics_repository,
        aggregation_service=aggregation_service,
        time_series_service=time_series_service,
        comparison_service=Mock(),
    )

    # Register the actual time-series tool.
    registry = FinancialToolRegistry()

    registry.register(
        FinancialTimeSeriesTool(analytics_service)
    )

    executor = FinancialToolExecutor(registry)

    # Mock only the LLM provider.
    provider = AsyncMock(spec=BaseLLMProvider)

    tool_call = AgentToolCall(
        call_id="monthly_timeseries_call",
        tool_name="get_financial_time_series",
        arguments={
            "period": {
                "start_at": "2026-01-01T00:00:00+00:00",
                "end_at": "2026-04-01T00:00:00+00:00",
                "granularity": "MONTHLY",
            }
        },
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(tool_call,),
        ),
        AgentMessage(
            role="assistant",
            content=(
                "January recorded NGN 50,000 in credits "
                "and NGN 10,000 in debits. February recorded "
                "NGN 80,000 in credits and NGN 20,000 in "
                "debits. March recorded NGN 100,000 in "
                "credits and NGN 30,000 in debits."
            ),
        ),
    ]

    orchestrator = AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=AgentMessageBuilder(),
    )

    request = AgentRequest(
        question=(
            "Show me my monthly transaction activity "
            "from January through March 2026."
        )
    )

    context = AgentExecutionContext(
        account_id=account_id,
    )

    response = await orchestrator.run(
        request=request,
        context=context,
    )

    # Verify orchestration.
    assert response.tool_calls_used == 1
    assert response.iterations == 2

    # Inspect actual analytics evidence returned to the LLM.
    tool_message = [
        message 
        for message in provider.generate.await_args_list[1]
        .kwargs["messages"]
        if message.role == "tool"
    ][0]

    tool_result = json.loads(tool_message.content)

    assert tool_result["result"]["success"] is True

    data = tool_result["result"]["data"]

    assert len(data["buckets"]) == 3

    expected = [
        ("2026-01-01", "50000.00", "10000.00"),
        ("2026-02-01", "80000.00", "20000.00"),
        ("2026-03-01", "100000.00", "30000.00"),
    ]

    for bucket, (month, expected_credit, expected_debit) in zip(
        data["buckets"],
        expected,
        strict=True,
    ):
        assert bucket["bucket_start"].startswith(month)

        currency = next(
            item
            for item in bucket["currencies"]
            if item["currency"] == "NGN"
        )

        assert currency["total_credit_amount"] == expected_credit
        assert currency["total_debit_amount"] == expected_debit 


@pytest.mark.asyncio
async def test_agent_compares_financial_periods_using_persisted_transactions(
    db_session,
):
    account_id = uuid4()

    transaction_data = [
        # January
        ("2026-01-10", "100000.00", "CREDIT"),
        ("2026-01-20", "60000.00", "DEBIT"),

        # February
        ("2026-02-10", "150000.00", "CREDIT"),
        ("2026-02-20", "80000.00", "DEBIT"),
    ]

    transactions = []

    for date_value, amount, transaction_type in transaction_data:
        transaction_date = datetime.fromisoformat(
            date_value
        ).replace(tzinfo=timezone.utc)

        transactions.append(
            FinancialTransaction(
                account_id=account_id,
                source_system="fintech_app",
                source_transaction_id=uuid4(),
                reference=f"REF-{uuid4().hex[:10]}",
                amount=Decimal(amount),
                currency="NGN",
                transaction_type=transaction_type,
                status="SUCCESS",
                description="Period comparison integration test",
                created_at=transaction_date,
                updated_at=transaction_date,
            )
        )

    db_session.add_all(transactions)
    await db_session.flush()

    # Build real analytics dependencies.
    analytics_repository = AnalyticsRepository(db_session)

    aggregation_service = FinancialAggregationService()

    time_series_service = TimeSeriesAnalyticsService(
        aggregation_service=aggregation_service,
    )

    comparison_service = FinancialPeriodComparisonService()

    analytics_service = FinancialAnalyticsService(
        repository=analytics_repository,
        aggregation_service=aggregation_service,
        time_series_service=time_series_service,
        comparison_service=comparison_service,
    )

    # Register the actual period comparison tool.
    registry = FinancialToolRegistry()

    registry.register(
        FinancialPeriodComparisonTool(analytics_service)
    )

    executor = FinancialToolExecutor(registry)

    # Mock only the LLM provider.
    provider = AsyncMock(spec=BaseLLMProvider)

    tool_call = AgentToolCall(
        call_id="period_comparison_call",
        tool_name="compare_financial_periods",
        arguments={
            "previous_period": {
                "start_at": "2026-01-01T00:00:00+00:00",
                "end_at": "2026-02-01T00:00:00+00:00",
            },
            "current_period": {
                "start_at": "2026-02-01T00:00:00+00:00",
                "end_at": "2026-03-01T00:00:00+00:00",
            },
        },
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(tool_call,),
        ),
        AgentMessage(
            role="assistant",
            content=(
                "Your net movement improved from NGN 40,000 "
                "in January to NGN 70,000 in February, "
                "an increase of NGN 30,000."
            ),
        ),
    ]

    orchestrator = AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=AgentMessageBuilder(),
    )

    request = AgentRequest(
        question=(
            "Compare my financial activity in January and "
            "February 2026. Did my net movement improve?"
        )
    )

    context = AgentExecutionContext(
        account_id=account_id,
    )

    response = await orchestrator.run(
        request=request,
        context=context,
    )

    # Verify orchestration.
    assert response.tool_calls_used == 1
    assert response.iterations == 2

    # Inspect the actual comparison tool result.
    tool_messages = [
        message 
        for message in provider.generate.await_args_list[1]
        .kwargs["messages"]
        if message.role == "tool"
    ]

    assert len(tool_messages) == 1

    tool_result = json.loads(tool_messages[0].content)

    assert tool_result["result"]["success"] is True

    data = tool_result["result"]["data"]

    # Inspect the actual comparison metrics.
    serialized_result = json.dumps(
        data,
        ensure_ascii=False,
    )

    assert "40000" in serialized_result
    assert "70000" in serialized_result
    assert "30000" in serialized_result

    assert "NGN 40,000" in response.answer
    assert "NGN 70,000" in response.answer
    assert "NGN 30,000" in response.answer

@pytest.mark.asyncio
async def test_agent_executes_multiple_financial_tools(
    db_session,
):

    # 1. Persist transactions for Q1 2026

    account_id = uuid4()

    transaction_data = [
        ("2026-01-10", "50000.00", "CREDIT"),
        ("2026-01-20", "10000.00", "DEBIT"),
        ("2026-02-10", "80000.00", "CREDIT"),
        ("2026-02-20", "20000.00", "DEBIT"),
        ("2026-03-10", "100000.00", "CREDIT"),
        ("2026-03-20", "30000.00", "DEBIT"),
    ]

    transactions = []

    for date_value, amount, transaction_type in transaction_data:
        transaction_date = datetime.fromisoformat(
            date_value
        ).replace(tzinfo=timezone.utc)

        transactions.append(
            FinancialTransaction(
                account_id=account_id,
                source_system="fintech_app",
                source_transaction_id=uuid4(),
                reference=f"REF-{uuid4().hex[:10]}",
                amount=Decimal(amount),
                currency="NGN",
                transaction_type=transaction_type,
                status="SUCCESS",
                description="Multiple tool integration test",
                created_at=transaction_date,
                updated_at=transaction_date,
            )
        )

    db_session.add_all(transactions)   
    await db_session.flush()


    # 2. Build real analytics dependencies

    analytics_repository = AnalyticsRepository(db_session)

    aggregation_service = FinancialAggregationService()

    time_series_service = TimeSeriesAnalyticsService(
        aggregation_service=aggregation_service,
    )

    analytics_service = FinancialAnalyticsService(
        repository=analytics_repository,
        aggregation_service=aggregation_service,
        time_series_service=time_series_service,
        comparison_service=Mock()
    )

    # 3. Register both actual financial tools

    registry = FinancialToolRegistry()

    registry.register(
        FinancialSummaryTool(analytics_service)
    )

    registry.register(
        FinancialTimeSeriesTool(analytics_service)
    )

    executor = FinancialToolExecutor(registry)

    # 4. Configure the mocked LLM provider

    provider = AsyncMock(spec=BaseLLMProvider)

    summary_call = AgentToolCall(
        call_id="q1_summary_call",
        tool_name="get_financial_summary",
        arguments={
            "period": {
                "start_at": "2026-01-01T00:00:00+00:00",
                "end_at": "2026-04-01T00:00:00+00:00",
            }
        },
    )

    time_series_call = AgentToolCall(
        call_id="q1_timeseries_call",
        tool_name="get_financial_time_series",
        arguments={
            "period": {
                "start_at": "2026-01-01T00:00:00+00:00",
                "end_at": "2026-04-01T00:00:00+00:00",
                "granularity": "MONTHLY",
            }
        },
    )

    provider.generate.side_effect = [
        AgentMessage(
            role="assistant",
            tool_calls=(
                summary_call,
                time_series_call,
            ),
        ),
        AgentMessage(
            role="assistant",
            content=(
                "For Q1 2026, you recorded NGN 230,000 "
                "in credits and NGN 60,000 in debits, "
                "giving a net movement of NGN 170,000. "
                "Your monthly credit activity increased "
                "from NGN 50,000 in January to NGN 100,000 "
                "in March."
            ),
        ),
    ]

    # 5. Build the real orchestrator

    orchestrator = AgentOrchestrator(
        provider=provider,
        registry=registry,
        tool_executor=executor,
        message_builder=AgentMessageBuilder(),
    )

    request = AgentRequest(
        question=(
            "Give me my Q1 2026 financial summary and "
            "show me how my transaction activity changed "
            "each month."
        )
    )

    context = AgentExecutionContext(
        account_id=account_id,
    )

    # 6. Execute the agent

    response = await orchestrator.run(
        request=request,
        context=context,
    )

    # 7. Verify orchestration

    assert response.tool_calls_used == 2
    assert response.iterations == 2

    assert provider.generate.await_count == 2

    # 8. Inspect both tool results.

    second_call_messages = (
        provider.generate.await_args_list[1]
        .kwargs["messages"]
    )

    tool_messages = [
        message 
        for message in second_call_messages
        if message.role == "tool"
    ]

    assert len(tool_messages) == 2

    results_by_call_id = {
        message.tool_call_id: json.loads(message.content)
        for message in tool_messages
    }

    summary_result = results_by_call_id["q1_summary_call"]
    time_series_result = results_by_call_id["q1_timeseries_call"]

    assert summary_result["result"]["success"] is True
    assert time_series_result["result"]["success"] is True

    # 9. Verify the summary result

    summary_json = json.dumps(
        summary_result["result"]["data"],
        ensure_ascii=False,
    )

    assert "230000" in summary_json
    assert "60000" in summary_json
    assert "170000" in summary_json 


    # 10. Verify the time-series result

    time_series_data = time_series_result["result"]["data"]

    assert len(time_series_data["buckets"]) == 3

    expected_months = [
        ("2026-01-01", "50000.00", "10000.00"),
        ("2026-02-01", "80000.00", "20000.00"),
        ("2026-03-01", "100000.00", "30000.00"),
    ]

    for bucket, expected in zip(
        time_series_data["buckets"],
        expected_months,
        strict=True,
    ):
        month, expected_credit, expected_debit = expected

        assert bucket["bucket_start"].startswith(month)

        currency = next(
            item
            for item in bucket["currencies"]
            if item["currency"] == "NGN"
        )

        assert currency["total_credit_amount"] == expected_credit
        assert currency["total_debit_amount"] == expected_debit

    # 11. Verify the final assistant response

    assert "NGN 230,000" in response.answer
    assert "NGN 60,000" in response.answer
    assert "NGN 170,000" in response.answer 