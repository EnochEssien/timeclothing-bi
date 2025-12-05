"""
Tool wrapper for Daily Debtors Report (Phase 5).

Executes the standalone daily_debtors_report.py script for morning meetings.
Simplified 2-page report focused on Top 10, critical risk, and no-credit ratings.

BACKUP: Phase 1 debtors_analysis.py remains unchanged for historical reference.
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def run_debtors_analysis() -> str:
    """
    Generate daily debtors report for morning meetings (Phase 5 - Simplified).

    This tool creates a 2-page report focused on actionable debtors information:
    - Top 10 Debtors (with customer names)
    - Critical Risk Report (red/yellow/green traffic lights)
    - No-Credit-Limit Rating System (A+ to D based on payment behavior)

    Removes from Phase 1:
    - Financial Impact by Risk Category
    - Risk Waterfall chart

    Traffic Light Logic:
    - 🔴 Red: Over credit limit (>100% utilization)
    - 🟡 Yellow: Near limit (90-100% utilization)
    - 🟢 Green: Within limit (<90% utilization)

    No-Credit Rating System (NEW):
    - A+: <30 days average payment
    - A: 30-45 days
    - B: 45-60 days
    - C: 60-90 days
    - D: >90 days

    The analysis generates:
    - 2-page PDF report for daily morning meetings
    - CSV exports: top 10 debtors, critical risk, no-credit ratings

    Focus:
    - Customers over or near credit limits
    - Collections prioritization
    - Payment behavior trends

    Returns:
        str: Status message with report location, key findings, and file paths.
             Returns error message if analysis fails.

    Example outputs:
        - analyses/output/reports/daily_debtors_report.pdf (2 pages)
        - analyses/output/daily_top10_debtors.csv
        - analyses/output/daily_critical_risk.csv
        - analyses/output/daily_nocredit_ratings.csv
    """
    # Get the path to the daily_debtors_report.py script (Phase 5)
    script_path = Path(__file__).resolve().parent.parent / "daily_debtors_report.py"

    if not script_path.exists():
        return f"❌ Error: daily_debtors_report.py not found at {script_path}"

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
                "✅ Daily Debtors Report Complete!\n\n"
                "📊 Reports Generated (2-page format for morning meetings):\n"
                "   • PDF Report: analyses/output/reports/daily_debtors_report.pdf\n"
                "   • CSV Exports: analyses/output/daily_*.csv (3 files)\n\n"
                "🔑 Key Features:\n"
                "   • Top 10 debtors with customer names\n"
                "   • Critical risk report (over/near limit)\n"
                "   • NEW: No-credit-limit rating system (A+ to D)\n"
                "   • Traffic light status throughout\n\n"
                "📁 CSV Files:\n"
                "   1. daily_top10_debtors.csv - Top 10 customers by balance\n"
                "   2. daily_critical_risk.csv - Over/near limit accounts\n"
                "   3. daily_nocredit_ratings.csv - Payment behavior ratings\n\n"
                "🚦 Traffic Light Legend:\n"
                "   • 🔴 Red: Over credit limit (>100%)\n"
                "   • 🟡 Yellow: Near limit (90-100%)\n"
                "   • 🟢 Green: Within limit (<90%)\n\n"
                "📊 No-Credit Rating System:\n"
                "   • A+: <30 days avg payment (excellent)\n"
                "   • A: 30-45 days (good)\n"
                "   • B: 45-60 days (moderate)\n"
                "   • C: 60-90 days (slow)\n"
                "   • D: >90 days (very slow)\n\n"
                "💡 Use This For:\n"
                "   • Daily collections prioritization\n"
                "   • Credit limit review decisions\n"
                "   • Customer payment behavior monitoring\n\n"
                f"✨ Analysis completed successfully.\n\n"
                f"Script output:\n{result.stdout}"
            )
        else:
            # Error - return stderr
            return (
                f"❌ Daily debtors report failed with return code {result.returncode}\n\n"
                f"Error details:\n{result.stderr}\n\n"
                f"Standard output:\n{result.stdout}"
            )

    except subprocess.TimeoutExpired:
        return "❌ Error: Daily debtors report timed out after 5 minutes"
    except Exception as e:
        return f"❌ Error executing daily debtors report: {str(e)}"
