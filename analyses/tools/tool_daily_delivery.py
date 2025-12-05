"""
Tool wrapper for Daily Delivery Report (Phase 5).

Executes the standalone daily_delivery_report.py script for morning meetings.
Simplified 2-page report focused on critical orders pipeline and production capacity.
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def run_daily_delivery_report() -> str:
    """
    Generate daily delivery report for morning meetings (Phase 5 - Simplified).

    This tool creates a 2-page report focused on delivery performance:
    - Page 1: Critical Orders Pipeline (late deliveries + missing POs)
    - Page 2: Production Capacity Dashboard (60-day Gantt chart)

    Traffic Light Logic:
    - 🔴 Red: Late >10 days (delivery >10 days after ERP promise)
    - 🟡 Yellow/Amber: Late 5-10 days (borderline late)
    - 🟢 Green: On time or early (<5 days late)

    PO Status Indicators:
    - ✓ Green checkmark: PO present
    - ✗ Red X: PO missing

    Red Flags:
    - Late >10 days (delivery risk)
    - No PO + Due <3 weeks (urgent)
    - FIFO >14 days (queue depth risk)

    The analysis generates:
    - 2-page PDF report for daily morning meetings
    - CSV exports: consolidated critical orders, detailed pipeline
    - Production capacity dashboard PNG

    Focus:
    - Orders requiring immediate customer contact
    - Production capacity planning
    - Missing purchase order follow-up
    - Realistic delivery date visibility

    Returns:
        str: Status message with report location, key findings, and file paths.
             Returns error message if analysis fails.

    Example outputs:
        - analyses/output/reports/daily_delivery_report.pdf (2 pages)
        - analyses/output/daily_pipeline_critical_orders_consolidated.csv
        - analyses/output/daily_pipeline_critical_orders_detailed.csv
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
                "   • CSV Exports: analyses/output/daily_pipeline_*.csv (2 files)\n"
                "   • Capacity Dashboard: analyses/output/production_capacity_dashboard.png\n\n"
                "🔑 Key Features:\n"
                "   • Page 1: Critical orders pipeline (late + missing POs)\n"
                "   • Page 2: Production capacity dashboard (60-day forecast)\n"
                "   • Traffic light status (Red/Amber/Green)\n"
                "   • PO status indicators (✓/✗)\n"
                "   • Consolidated order grouping\n\n"
                "📁 CSV Files:\n"
                "   1. daily_pipeline_critical_orders_consolidated.csv - Matches PDF\n"
                "   2. daily_pipeline_critical_orders_detailed.csv - All order lines\n\n"
                "🚦 Traffic Light Legend:\n"
                "   • 🔴 Red: Late >10 days (critical)\n"
                "   • 🟡 Amber: Late 5-10 days (warning)\n"
                "   • 🟢 Green: On time or early\n\n"
                "📋 PO Status:\n"
                "   • ✓ Green: PO received\n"
                "   • ✗ Red: PO missing (requires follow-up)\n\n"
                "🚩 Red Flags:\n"
                "   • Late >10 days: Delivery risk\n"
                "   • No PO <3 weeks: Urgent procurement needed\n"
                "   • FIFO >14 days: Queue depth concern\n\n"
                "💡 Use This For:\n"
                "   • Daily customer communication planning\n"
                "   • Production capacity monitoring\n"
                "   • Missing PO follow-up\n"
                "   • Delivery promise management\n\n"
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
