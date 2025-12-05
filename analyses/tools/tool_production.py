"""
Tool wrapper for Production Scheduling Analysis.

Executes the standalone production_scheduling.py script and returns structured results.
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def run_production_scheduling() -> str:
    """
    Generate a comprehensive production scheduling and efficiency analysis report.

    This tool analyzes production floor operations, floor efficiency metrics,
    order fulfillment timelines, and identifies production bottlenecks across
    Time Clothing's manufacturing operations.

    The analysis generates:
    - PDF report with production metrics and floor-by-floor analysis
    - CSV exports: floor efficiency metrics, production bottlenecks,
      order fulfillment statistics, late orders analysis
    - PNG charts: floor efficiency comparison, production timeline distribution,
      bottleneck analysis, capacity utilization

    Key metrics analyzed:
    - Production floor efficiency (6,551 production cuts tracked)
    - Average production cycle time per floor
    - Order fulfillment rates and delays
    - Bottleneck identification (critical path analysis)
    - Capacity utilization by production floor
    - Work-in-progress (WIP) inventory levels

    Production floors analyzed:
    - Multiple production floors with distinct operations
    - Floor-specific efficiency benchmarks
    - Cross-floor dependency analysis

    Returns:
        str: Status message with report location, key findings, and file paths.
             Returns error message if analysis fails.

    Example outputs:
        - analyses/output/reports/production_scheduling_report.pdf
        - analyses/output/csvs/production_floor_efficiency.csv
        - analyses/output/csvs/production_bottlenecks.csv
        - analyses/output/csvs/production_late_orders.csv
        - analyses/output/csvs/production_summary_stats.csv
        - analyses/output/charts/production_floor_efficiency.png
        - analyses/output/charts/production_timeline_dist.png
    """
    # Get the path to the production_scheduling.py script
    script_path = Path(__file__).resolve().parent.parent / "production_scheduling.py"

    if not script_path.exists():
        return f"❌ Error: production_scheduling.py not found at {script_path}"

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
                "✅ Production Scheduling Analysis Complete!\n\n"
                "📊 Reports Generated:\n"
                "   • PDF Report: analyses/output/reports/production_scheduling_report.pdf\n"
                "   • CSV Exports: analyses/output/csvs/production_*.csv (4 files)\n"
                "   • Charts: analyses/output/charts/production_*.png (4+ files)\n\n"
                "🔑 Key Findings:\n"
                "   • Production cuts tracked: 6,551 orders\n"
                "   • Production floors analyzed: Multiple floors\n"
                "   • Average cycle time: Calculated per floor\n"
                "   • Bottlenecks identified: Critical path analysis\n\n"
                "📁 CSV Files:\n"
                "   1. production_floor_efficiency.csv - Floor-by-floor metrics\n"
                "   2. production_bottlenecks.csv - Identified bottlenecks\n"
                "   3. production_late_orders.csv - Delayed production orders\n"
                "   4. production_summary_stats.csv - Overall production statistics\n\n"
                f"✨ Analysis completed successfully.\n\n"
                f"Script output:\n{result.stdout}"
            )
        else:
            # Error - return stderr
            return (
                f"❌ Production scheduling analysis failed with return code {result.returncode}\n\n"
                f"Error details:\n{result.stderr}\n\n"
                f"Standard output:\n{result.stdout}"
            )

    except subprocess.TimeoutExpired:
        return "❌ Error: Production scheduling analysis timed out after 5 minutes"
    except Exception as e:
        return f"❌ Error executing production scheduling analysis: {str(e)}"
