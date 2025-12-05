"""
Tool wrappers for Time Clothing Business Intelligence analyses.

This package converts standalone analysis scripts into LLM-callable tools
using the AISuite framework. Each tool wrapper executes the corresponding
analysis script via subprocess while preserving the original implementation.

Available Tools (Phase 5 - Simplified for Daily Meetings):
- tool_debtors: Daily debtors report (Top 10, critical risk, ratings)
- tool_production: Production scheduling and efficiency analysis
- tool_cashflow: Daily cash flow forecast (balance + pipeline)
- tool_delivery: Daily delivery report (pipeline list, Gantt chart)
- tool_cleanup: Report organization and cleanup
- tool_query: Ad-hoc data queries using agentic reflection
"""

from .tool_debtors import run_debtors_analysis
from .tool_production import run_production_scheduling
from .tool_cashflow import run_cashflow_forecast
from .tool_daily_delivery import run_daily_delivery_report
from .tool_cleanup import run_cleanup
from .tool_query import run_adhoc_query

__all__ = [
    'run_debtors_analysis',
    'run_production_scheduling',
    'run_cashflow_forecast',
    'run_daily_delivery_report',
    'run_cleanup',
    'run_adhoc_query'
]
