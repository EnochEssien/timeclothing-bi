#!/usr/bin/env python3
"""
Cleanup Script: Organize Analysis Reports
Time Clothing Business Analysis System

This script organizes generated PDF reports into a dedicated reports folder
for easy client access and presentation.

Usage:
    python analyses/cleanup.py
"""

import shutil
from pathlib import Path
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def organize_reports():
    """
    Copy all PDF reports from output/ to output/reports/ for easy access.

    This makes it simple to:
    - Share reports with clients (just send the reports folder)
    - Archive reports (copy the reports folder)
    - Find the latest reports without searching through CSVs and PNGs
    """

    # Define paths
    ANALYSES_DIR = Path(__file__).resolve().parent
    OUTPUT_DIR = ANALYSES_DIR / "output"
    REPORTS_DIR = OUTPUT_DIR / "reports"
    GUIDES_DIR = OUTPUT_DIR / "guides"

    logger.info("=" * 80)
    logger.info("CLEANUP: Organizing PDF Reports and Documentation")
    logger.info("=" * 80)
    logger.info("")

    # Check if output directory exists
    if not OUTPUT_DIR.exists():
        logger.error(f"Output directory not found: {OUTPUT_DIR}")
        logger.error("Please run the analysis scripts first.")
        return False

    # Create reports and guides directories
    REPORTS_DIR.mkdir(exist_ok=True)
    GUIDES_DIR.mkdir(exist_ok=True)
    logger.info(f"Reports directory: {REPORTS_DIR}")
    logger.info(f"Guides directory: {GUIDES_DIR}")
    logger.info("")

    # Find all PDF files in output directory (not in subdirectories)
    pdf_files = list(OUTPUT_DIR.glob("*.pdf"))

    if not pdf_files:
        logger.warning("No PDF reports found in output directory.")
        logger.info("Please run the analysis scripts to generate reports:")
        logger.info("  - python analyses/debtors_analysis.py")
        logger.info("  - python analyses/production_scheduling.py")
        logger.info("  - python analyses/cross_domain_analysis.py")
        logger.info("  - python analyses/delivery_estimation.py")
        return False

    logger.info(f"Found {len(pdf_files)} PDF report(s):")
    logger.info("")

    # Copy each PDF to reports folder
    copied_count = 0
    for pdf_file in sorted(pdf_files):
        try:
            destination = REPORTS_DIR / pdf_file.name
            shutil.copy2(pdf_file, destination)

            # Get file size in MB
            size_mb = pdf_file.stat().st_size / (1024 * 1024)

            logger.info(f"  ✓ {pdf_file.name} ({size_mb:.2f} MB)")
            copied_count += 1

        except Exception as e:
            logger.error(f"  ✗ Failed to copy {pdf_file.name}: {e}")

    logger.info("")
    logger.info("=" * 80)
    logger.info("Organizing Documentation Guides")
    logger.info("=" * 80)
    logger.info("")

    # Copy guide markdown files
    guide_files = [
        "DEBTORS_GUIDE.md",
        "PRODUCTION_GUIDE.md",
        "DELIVERY_GUIDE.md"
    ]

    guides_copied = 0
    for guide_name in guide_files:
        source = ANALYSES_DIR / guide_name
        if source.exists():
            try:
                destination = GUIDES_DIR / guide_name
                shutil.copy2(source, destination)

                # Get file size in KB
                size_kb = source.stat().st_size / 1024

                logger.info(f"  ✓ {guide_name} ({size_kb:.1f} KB)")
                guides_copied += 1

            except Exception as e:
                logger.error(f"  ✗ Failed to copy {guide_name}: {e}")
        else:
            logger.warning(f"  ⚠ {guide_name} not found")

    logger.info("")
    logger.info("=" * 80)
    logger.info(f"✓ Cleanup Complete")
    logger.info("=" * 80)
    logger.info(f"  • {copied_count} PDF report(s) organized")
    logger.info(f"  • {guides_copied} documentation guide(s) organized")
    logger.info("")
    logger.info(f"Reports location: {REPORTS_DIR}")
    logger.info(f"Guides location: {GUIDES_DIR}")
    logger.info("")
    logger.info("PDF Reports:")
    for pdf_file in sorted(REPORTS_DIR.glob("*.pdf")):
        logger.info(f"  • {pdf_file.name}")

    logger.info("")
    logger.info("Documentation Guides:")
    for guide_file in sorted(GUIDES_DIR.glob("*.md")):
        logger.info(f"  • {guide_file.name}")

    logger.info("")
    logger.info("You can now:")
    logger.info("  1. Share the 'reports' folder with clients (PDFs)")
    logger.info("  2. Share the 'guides' folder with clients (documentation)")
    logger.info("  3. Archive both folders by date")
    logger.info("  4. Easily distribute complete analysis packages")
    logger.info("")

    return True


def main():
    """Main execution function."""
    try:
        success = organize_reports()
        if not success:
            exit(1)
    except Exception as e:
        logger.error(f"Error during cleanup: {e}", exc_info=True)
        exit(1)


if __name__ == "__main__":
    main()
