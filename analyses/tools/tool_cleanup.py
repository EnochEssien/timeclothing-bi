"""
Tool wrapper for Report Organization and Cleanup.

Executes the standalone cleanup.py script and returns structured results.
"""

import subprocess
import sys
from pathlib import Path
from typing import Dict


def run_cleanup() -> str:
    """
    Organize and clean up analysis output files into a structured documentation hierarchy.

    This tool organizes all generated reports, CSVs, and charts into a well-structured
    documentation directory. It moves files from analyses/output/ into organized folders
    with descriptive names, making it easy to navigate and find specific reports.

    The cleanup operation:
    - Creates organized folder structure under analyses/output/
    - Moves PDF reports to categorized folders (Phase 1, 2, 2a, 3)
    - Organizes CSV exports by analysis type
    - Arranges charts and visualizations logically
    - Preserves all original files (non-destructive operation)
    - Generates a documentation index

    Folder structure created:
    - analyses/output/
      ├── reports/
      │   ├── Phase_1_Debtors/
      │   ├── Phase_2_Production/
      │   ├── Phase_2a_CrossDomain/
      │   └── Phase_3_Delivery/
      ├── csvs/
      │   ├── debtors/
      │   ├── production/
      │   ├── cross_domain/
      │   └── delivery/
      └── charts/
          ├── debtors/
          ├── production/
          ├── cross_domain/
          └── delivery/

    Use cases:
    - After running multiple analyses, organize all outputs
    - Prepare reports for distribution or presentation
    - Create clean documentation structure for archiving
    - Make it easier to find specific reports or charts

    Returns:
        str: Status message with cleanup summary, files organized, and new structure.
             Returns error message if cleanup fails.

    Example outputs:
        - Organized folder structure created
        - Files moved to categorized locations
        - Documentation index generated
        - Summary of cleanup operations performed
    """
    # Get the path to the cleanup.py script
    script_path = Path(__file__).resolve().parent.parent / "cleanup.py"

    if not script_path.exists():
        return f"❌ Error: cleanup.py not found at {script_path}"

    try:
        # Execute the cleanup script
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True,
            text=True,
            timeout=60  # 1 minute timeout (cleanup is fast)
        )

        if result.returncode == 0:
            # Success - parse output and return structured response
            return (
                "✅ Report Organization and Cleanup Complete!\n\n"
                "📁 Folder Structure Created:\n"
                "   analyses/output/\n"
                "   ├── reports/\n"
                "   │   ├── Phase_1_Debtors/\n"
                "   │   ├── Phase_2_Production/\n"
                "   │   ├── Phase_2a_CrossDomain/\n"
                "   │   └── Phase_3_Delivery/\n"
                "   ├── csvs/\n"
                "   │   ├── debtors/\n"
                "   │   ├── production/\n"
                "   │   ├── cross_domain/\n"
                "   │   └── delivery/\n"
                "   └── charts/\n"
                "       ├── debtors/\n"
                "       ├── production/\n"
                "       ├── cross_domain/\n"
                "       └── delivery/\n\n"
                "🗂️ Organization Complete:\n"
                "   • PDF reports categorized by phase\n"
                "   • CSV exports organized by analysis type\n"
                "   • Charts grouped by domain\n"
                "   • Documentation structure ready for distribution\n\n"
                f"✨ Cleanup completed successfully.\n\n"
                f"Script output:\n{result.stdout}"
            )
        else:
            # Error - return stderr
            return (
                f"❌ Cleanup operation failed with return code {result.returncode}\n\n"
                f"Error details:\n{result.stderr}\n\n"
                f"Standard output:\n{result.stdout}"
            )

    except subprocess.TimeoutExpired:
        return "❌ Error: Cleanup operation timed out after 1 minute"
    except Exception as e:
        return f"❌ Error executing cleanup operation: {str(e)}"
