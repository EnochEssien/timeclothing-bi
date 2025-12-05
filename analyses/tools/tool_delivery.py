"""
Tool wrapper for Daily Delivery Report (Phase 5).

Executes the standalone daily_delivery_report.py script for morning meetings.
Simplified 2-page report focused on pipeline list (Red & Amber status only) and capacity dashboard.

Automatic Prerequisites:
- Automatically runs production_scheduling.py if production_schedule.csv doesn't exist
- No manual prerequisite execution required

BACKUP: Phase 3 delivery_estimation.py remains unchanged for historical reference.
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def run_delivery_estimation() -> str:
    """
    Generate daily delivery report for morning meetings (Phase 5 - Simplified).

    This tool creates a 2-page report focused on actionable delivery information:
    - Tool 1: Pipeline List with customer names, ERP vs estimated dates (Red & Amber status only)
    - Tool 2: Production Capacity Dashboard showing utilization and days until dry (60 days)

    Red Flags:
    - Late >10 days (delivery >10 days after ERP promise)
    - No Purchase Order + Due Date <3 weeks (NEW)
    - FIFO >14 days (queue pushes completion >14 days from today)

    Traffic Light Logic:
    - 🔴 Red: Deviation < -10 days OR no PO <21 days
    - 🟡 Yellow: Deviation -5 to -10 days OR PO missing >21 days
    - 🟢 Green: Deviation >= -5 days AND PO present

    Automatic Prerequisites:
    - Automatically runs production_scheduling.py if production_schedule.csv doesn't exist
    - No manual prerequisite execution required (fully self-contained)

    The analysis generates:
    - 2-page PDF report for daily morning meetings
    - Critical orders pipeline list (CSV export - Red & Amber status only)
    - Production capacity dashboard (PNG)

    Focus:
    - Customers to contact today
    - Orders with missing purchase orders (<3 weeks due)
    - Production capacity bottlenecks
    - Days until production lines "run dry"
    - Actionable recommendations per line

    Business value:
    - Quick daily actionable insights
    - Identify customers needing delivery date updates
    - Flag orders missing purchase orders
    - See when production lines run dry (60-day forecast)
    - Get immediate recommendations (outsource/add shifts)

    Returns:
        str: Status message with report location, key findings, and file paths.
             Returns error message if analysis fails.

    Example outputs:
        - analyses/output/reports/daily_delivery_report.pdf (2 pages)
        - analyses/output/daily_pipeline_critical_orders.csv
        - analyses/output/production_capacity_dashboard.png
    """
    # Get the path to the daily_delivery_report.py script (Phase 5)
    script_path = Path(__file__).resolve().parent.parent / "daily_delivery_report.py"

    if not script_path.exists():
        return f"❌ Error: daily_delivery_report.py not found at {script_path}"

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
                "✅ Daily Delivery Report Complete!\n\n"
                "📊 Reports Generated (2-page format for morning meetings):\n"
                "   • PDF Report: analyses/output/reports/daily_delivery_report.pdf\n"
                "   • CSV Export: analyses/output/daily_pipeline_critical_orders.csv\n"
                "   • Capacity Dashboard: analyses/output/production_capacity_dashboard.png\n\n"
                "🔑 Key Features:\n"
                "   • Pipeline list with Red & Amber status only (Green orders excluded)\n"
                "   • Automatic prerequisite execution (runs production scheduling if needed)\n"
                "   • Traffic light status (Red/Yellow/Green)\n"
                "   • NEW Red Flag: Orders with no PO <3 weeks due\n"
                "   • Capacity dashboard (60-day forecast)\n"
                "   • Days until lines run dry + actionable recommendations\n\n"
                "📋 Action Items:\n"
                "   • Customers to contact about delivery dates\n"
                "   • Orders missing purchase orders (urgent)\n"
                "   • Production capacity bottlenecks\n\n"
                "🚦 Traffic Light Legend:\n"
                "   • 🔴 Red: Late >10 days OR no PO <3 weeks\n"
                "   • 🟡 Yellow: Late 5-10 days OR PO missing >3 weeks\n"
                "   • 🟢 Green: On track with PO\n\n"
                "💡 Use This For:\n"
                "   • Daily morning meeting discussions\n"
                "   • Customer service call prioritization\n"
                "   • Production planning (60-day forecast)\n"
                "   • Deciding when to outsource or add shifts\n\n"
                f"✨ Analysis completed successfully.\n\n"
                f"Script output:\n{result.stdout}"
            )
        else:
            # Error - return stderr
            return (
                f"❌ Daily delivery report failed with return code {result.returncode}\n\n"
                f"Error details:\n{result.stderr}\n\n"
                f"Standard output:\n{result.stdout}"
            )

    except subprocess.TimeoutExpired:
        return "❌ Error: Daily delivery report timed out after 5 minutes"
    except Exception as e:
        return f"❌ Error executing daily delivery report: {str(e)}"
