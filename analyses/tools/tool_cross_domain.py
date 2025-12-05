"""
Tool wrapper for Cross-Domain Analysis (Phase 2a).

Executes the standalone cross_domain_analysis.py script and returns structured results.
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def run_cross_domain_analysis() -> str:
    """
    Generate a comprehensive cross-domain integrated business analysis report.

    This tool performs integrated analysis across multiple business domains including
    debtors, production, orders, and inventory. It identifies cross-functional
    insights, correlations, and business opportunities that span multiple operational areas.

    The analysis integrates data from:
    - Debtors and credit management
    - Production scheduling and efficiency
    - Sales orders and fulfillment
    - Inventory and raw materials
    - Financial performance

    The analysis generates:
    - PDF report with cross-domain insights and strategic recommendations
    - CSV exports: integrated metrics, cross-functional KPIs, correlation analysis,
      opportunity identification, risk assessment
    - PNG charts: correlation heatmaps, multi-dimensional analysis,
      business driver identification, trend analysis

    Key insights provided:
    - Customer-Production correlations (which customers impact production most)
    - Order-Inventory alignment (material availability vs. order commitments)
    - Credit-Fulfillment patterns (payment behavior vs. delivery performance)
    - Production-Financial efficiency (cost per unit vs. production time)
    - Cross-functional bottlenecks and optimization opportunities

    Business value:
    - Identifies hidden patterns across business functions
    - Reveals optimization opportunities not visible in single-domain analysis
    - Provides strategic insights for executive decision-making
    - Quantifies cross-functional risks and opportunities

    Returns:
        str: Status message with report location, key findings, and file paths.
             Returns error message if analysis fails.

    Example outputs:
        - analyses/output/reports/cross_domain_analysis_report.pdf
        - analyses/output/csvs/cross_domain_integrated_metrics.csv
        - analyses/output/csvs/cross_domain_correlations.csv
        - analyses/output/csvs/cross_domain_opportunities.csv
        - analyses/output/csvs/cross_domain_summary_stats.csv
        - analyses/output/charts/cross_domain_correlation_heatmap.png
        - analyses/output/charts/cross_domain_insights.png
    """
    # Get the path to the cross_domain_analysis.py script
    script_path = Path(__file__).resolve().parent.parent / "cross_domain_analysis.py"

    if not script_path.exists():
        return f"❌ Error: cross_domain_analysis.py not found at {script_path}"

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
                "✅ Cross-Domain Integrated Analysis Complete!\n\n"
                "📊 Reports Generated:\n"
                "   • PDF Report: analyses/output/reports/cross_domain_analysis_report.pdf\n"
                "   • CSV Exports: analyses/output/csvs/cross_domain_*.csv (4 files)\n"
                "   • Charts: analyses/output/charts/cross_domain_*.png (5+ files)\n\n"
                "🔑 Key Insights:\n"
                "   • Customer-Production correlations analyzed\n"
                "   • Order-Inventory alignment assessed\n"
                "   • Credit-Fulfillment patterns identified\n"
                "   • Cross-functional optimization opportunities found\n\n"
                "📁 CSV Files:\n"
                "   1. cross_domain_integrated_metrics.csv - Multi-domain KPIs\n"
                "   2. cross_domain_correlations.csv - Cross-functional correlations\n"
                "   3. cross_domain_opportunities.csv - Strategic opportunities\n"
                "   4. cross_domain_summary_stats.csv - Integrated statistics\n\n"
                "💡 Business Value:\n"
                "   • Strategic insights spanning multiple business functions\n"
                "   • Hidden patterns revealed through data integration\n"
                "   • Optimization opportunities not visible in single-domain analysis\n"
                "   • Executive-level decision support\n\n"
                f"✨ Analysis completed successfully.\n\n"
                f"Script output:\n{result.stdout}"
            )
        else:
            # Error - return stderr
            return (
                f"❌ Cross-domain analysis failed with return code {result.returncode}\n\n"
                f"Error details:\n{result.stderr}\n\n"
                f"Standard output:\n{result.stdout}"
            )

    except subprocess.TimeoutExpired:
        return "❌ Error: Cross-domain analysis timed out after 5 minutes"
    except Exception as e:
        return f"❌ Error executing cross-domain analysis: {str(e)}"
