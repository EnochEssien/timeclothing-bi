"""
Tool wrapper for Daily Cash Flow Report (Phase 5).

Executes the standalone daily_cashflow_report.py script for morning meetings.
Drastically simplified - CF forecast ONLY (client requested).

BACKUP: Phase 2a cross_domain_analysis.py remains unchanged for historical reference.
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def run_cashflow_forecast() -> str:
    """
    Generate daily cash flow forecast for morning meetings (Phase 5 - Simplified).

    This tool creates a 2-page report focused on cash flow exposure:
    - Formula: Total CF Exposure = Current Outstanding Debtors + Pipeline Orders Value
    - Pipeline = Orders where Status < 20 (incomplete)

    Removed from Phase 2a (client request):
    - Customer Creditworthiness vs Production Priority
    - Delivery Risk Score
    - Revenue at Risk
    - Customer LTV
    - Payment Performance by Floor

    Traffic Light Logic:
    - 🔴 Red: Over credit limit (>100% utilization)
    - 🟡 Yellow: Near limit (90-100% utilization)
    - 🟢 Green: Within limit (<90% utilization)
    - ⚪ Gray: No credit limit set

    The analysis generates:
    - 2-page PDF report for daily morning meetings
    - Page 1: Cash flow forecast by customer (Top 20)
    - Page 2: Monthly rollup forecast (next 6 months)
    - CSV export of full forecast

    Focus:
    - Cash flow exposure visibility
    - Customer payment monitoring
    - Pipeline value tracking
    - Monthly revenue forecasting

    Business value:
    - Quick daily cash flow snapshot
    - Identify high-exposure customers
    - Forecast incoming cash by month
    - Support working capital planning

    Returns:
        str: Status message with report location, key findings, and file paths.
             Returns error message if analysis fails.

    Example outputs:
        - analyses/output/reports/daily_cashflow_report.pdf (2 pages)
        - analyses/output/daily_cashflow_forecast.csv
    """
    # Get the path to the daily_cashflow_report.py script (Phase 5)
    script_path = Path(__file__).resolve().parent.parent / "daily_cashflow_report.py"

    if not script_path.exists():
        return f"❌ Error: daily_cashflow_report.py not found at {script_path}"

    try:
        # Execute the analysis script
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )

        if result.returncode == 0:
            # Success - parse output and return structured response
            return (
                "✅ Daily Cash Flow Forecast Complete!\n\n"
                "📊 Reports Generated (2-page format for morning meetings):\n"
                "   • PDF Report: analyses/output/reports/daily_cashflow_report.pdf\n"
                "   • CSV Export: analyses/output/daily_cashflow_forecast.csv\n\n"
                "🔑 Key Features:\n"
                "   • Page 1: Top 20 customers by CF exposure with traffic lights\n"
                "   • Page 2: Monthly revenue forecast (next 6 months)\n"
                "   • Cash flow formula: Current Balance + Pipeline Orders\n"
                "   • Traffic light status (Red/Yellow/Green/Gray)\n\n"
                "📋 Report Contents:\n"
                "   • Current outstanding balances\n"
                "   • Pipeline value (Status < 20)\n"
                "   • Total CF exposure per customer\n"
                "   • Monthly rollup by delivery date\n\n"
                "🚦 Traffic Light Legend:\n"
                "   • 🔴 Red: Over credit limit (>100%)\n"
                "   • 🟡 Yellow: Near limit (90-100%)\n"
                "   • 🟢 Green: Within limit (<90%)\n"
                "   • ⚪ Gray: No credit limit set\n\n"
                "💡 Use This For:\n"
                "   • Daily cash flow monitoring\n"
                "   • Working capital planning\n"
                "   • High-exposure customer identification\n"
                "   • Monthly revenue forecasting\n\n"
                f"✨ Analysis completed successfully.\n\n"
                f"Script output:\n{result.stdout}"
            )
        else:
            # Error - return stderr
            return (
                f"❌ Daily cash flow forecast failed with return code {result.returncode}\n\n"
                f"Error details:\n{result.stderr}\n\n"
                f"Standard output:\n{result.stdout}"
            )

    except subprocess.TimeoutExpired:
        return "❌ Error: Daily cash flow forecast timed out after 5 minutes"
    except Exception as e:
        return f"❌ Error executing daily cash flow forecast: {str(e)}"
