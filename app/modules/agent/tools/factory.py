from app.modules.agent.tools.registry import FinancialToolRegistry
from app.modules.agent.tools.financial import (
    FinancialSummaryTool,
    FinancialTimeSeriesTool,
    FinancialPeriodComparisonTool,
    ReconciliationRetrievalTool,
)
from app.modules.analytics.services.financial_analytics import (
    FinancialAnalyticsService,
)
from app.modules.reconciliation.services.reconciliation_persistence import (
    ReconciliationPersistenceService,
)

def build_financial_tool_registry(
    *,
    analytics_service: FinancialAnalyticsService,
    reconciliation_service: ReconciliationPersistenceService,
) -> FinancialToolRegistry:
    """
    Creates a registry containing all approved financial tools.
    """

    registry = FinancialToolRegistry()

    registry.register(
        FinancialSummaryTool(analytics_service)
    )
    registry.register(
        FinancialTimeSeriesTool(analytics_service)
    )
    registry.register(
        FinancialPeriodComparisonTool(analytics_service)
    )
    registry.register(
        ReconciliationRetrievalTool(reconciliation_service)
    )

    return registry 