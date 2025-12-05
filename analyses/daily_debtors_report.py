#!/usr/bin/env python3
"""
Phase 5: Daily Debtors Report for Morning Meetings
Time Clothing Business Analysis System

Simplified 2-page report focused on:
- Top 10 Debtors (with customer names)
- Critical Risk Report (red/yellow/green)
- No-Credit-Limit Rating System (A+ to D based on payment behavior)

Removes:
- Financial Impact by Risk Category
- Risk Waterfall chart

Traffic Light Logic:
- 🔴 Red: Over credit limit (>100% utilization)
- 🟡 Yellow: Near limit (90-100% utilization)
- 🟢 Green: Within limit (<90% utilization)

Author: Time Clothing Analysis System
Date: 2025-11-23
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import logging
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEBTORS_CSV = PROJECT_ROOT / "csvs" / "reference" / "master_data" / "debtors_master_file_listing.csv"
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_debtors_data():
    """
    Load and clean debtors master file.

    Returns:
        pd.DataFrame: Cleaned debtors data with numeric columns properly typed
    """
    if not DEBTORS_CSV.exists():
        raise FileNotFoundError(f"Debtors file not found: {DEBTORS_CSV}")

    logger.info(f"Loading debtors data from {DEBTORS_CSV}")

    # Load CSV with encoding handling
    try:
        df = pd.read_csv(DEBTORS_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed, trying latin-1")
        df = pd.read_csv(DEBTORS_CSV, encoding='latin-1')

    logger.info(f"Loaded {len(df)} debtor records")

    # Identify account, name, balance, credit limit, and days columns
    account_cols = [col for col in df.columns if 'account' in col.lower() and 'number' in col.lower()]
    name_cols = [col for col in df.columns if 'name' in col.lower()]
    balance_cols = [col for col in df.columns if 'balance' in col.lower()]
    credit_cols = [col for col in df.columns if 'credit' in col.lower() and 'limit' in col.lower()]
    days_cols = [col for col in df.columns if 'days' in col.lower() and ('pay' in col.lower() or 'average' in col.lower())]

    if not balance_cols:
        raise ValueError("Could not find Balance column")
    if not credit_cols:
        raise ValueError("Could not find Credit Limit column")

    # Use first match for each
    account_col = account_cols[0] if account_cols else 'Account number'
    name_col = name_cols[0] if name_cols else 'Name'
    balance_col = balance_cols[0]
    credit_col = credit_cols[0]
    days_col = days_cols[0] if days_cols else None

    # Rename to standard names
    df = df.rename(columns={
        account_col: 'Account',
        name_col: 'Name',
        balance_col: 'Balance',
        credit_col: 'Credit_Limit'
    })

    if days_col:
        df = df.rename(columns={days_col: 'Avg_Days_Pay'})
    else:
        df['Avg_Days_Pay'] = 0

    # Convert to numeric
    df['Balance'] = pd.to_numeric(df['Balance'], errors='coerce').fillna(0)
    df['Credit_Limit'] = pd.to_numeric(df['Credit_Limit'], errors='coerce').fillna(0)
    df['Avg_Days_Pay'] = pd.to_numeric(df['Avg_Days_Pay'], errors='coerce').fillna(0)

    logger.info(f"Data cleaned successfully")
    return df


def calculate_credit_utilization(df):
    """
    Calculate credit utilization percentage and categorize risk.

    Args:
        df: DataFrame with Balance and Credit_Limit columns

    Returns:
        DataFrame with additional columns: Utilization_Pct, Risk_Category, Traffic_Light
    """
    logger.info("Calculating credit utilization...")

    # Calculate utilization percentage
    df['Utilization_Pct'] = df.apply(
        lambda row: (row['Balance'] / row['Credit_Limit'] * 100)
        if row['Credit_Limit'] > 0 else 0,
        axis=1
    )

    # Categorize risk
    def classify_risk(row):
        if row['Credit_Limit'] == 0:
            return 'No Credit Limit'
        elif row['Utilization_Pct'] > 100:
            return 'Over Limit'
        elif row['Utilization_Pct'] >= 90:
            return 'Near Limit'
        else:
            return 'Within Limit'

    df['Risk_Category'] = df.apply(classify_risk, axis=1)

    # Traffic Light
    def get_traffic_light(row):
        if row['Risk_Category'] == 'Over Limit':
            return '🔴 Red'
        elif row['Risk_Category'] == 'Near Limit':
            return '🟡 Yellow'
        elif row['Risk_Category'] == 'Within Limit':
            return '🟢 Green'
        else:
            return '⚪ Gray'  # No credit limit

    df['Traffic_Light'] = df.apply(get_traffic_light, axis=1)

    logger.info("  Over Limit: {}".format(len(df[df['Risk_Category'] == 'Over Limit'])))
    logger.info("  Near Limit: {}".format(len(df[df['Risk_Category'] == 'Near Limit'])))
    logger.info("  Within Limit: {}".format(len(df[df['Risk_Category'] == 'Within Limit'])))
    logger.info("  No Credit Limit: {}".format(len(df[df['Risk_Category'] == 'No Credit Limit'])))

    return df


def calculate_nocredit_rating(df):
    """
    Rate customers without credit limits based on payment behavior.

    Rating System:
    - A+: <30 days avg payment
    - A: 30-45 days
    - B: 45-60 days
    - C: 60-90 days
    - D: >90 days

    Args:
        df: DataFrame with Avg_Days_Pay column

    Returns:
        DataFrame with No_Credit_Rating column
    """
    logger.info("Calculating no-credit-limit ratings...")

    def get_rating(avg_days):
        if avg_days < 30:
            return 'A+'
        elif avg_days < 45:
            return 'A'
        elif avg_days < 60:
            return 'B'
        elif avg_days < 90:
            return 'C'
        else:
            return 'D'

    # Only rate customers with no credit limit
    df['No_Credit_Rating'] = df.apply(
        lambda row: get_rating(row['Avg_Days_Pay'])
        if row['Credit_Limit'] == 0 else None,
        axis=1
    )

    # Traffic light for no-credit customers
    def get_nocredit_traffic_light(rating):
        if rating in ['A+', 'A']:
            return '🟢 Green'
        elif rating == 'B':
            return '🟡 Yellow'
        elif rating in ['C', 'D']:
            return '🔴 Red'
        else:
            return None

    df['No_Credit_Traffic_Light'] = df['No_Credit_Rating'].apply(get_nocredit_traffic_light)

    no_credit_count = len(df[df['Credit_Limit'] == 0])
    logger.info(f"  Rated {no_credit_count} customers without credit limits")

    return df


def generate_pdf_report(df, output_path):
    """
    Generate 2-page PDF report for daily meetings.

    Page 1: Top 10 Debtors + Critical Risk Report
    Page 2: No-Credit-Limit Rating System

    Args:
        df: Debtors DataFrame with all calculations
        output_path: Path to save PDF
    """
    logger.info("Generating daily debtors PDF report...")

    # Create PDF
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )

    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=12,
        alignment=TA_CENTER
    )
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#34495e'),
        spaceAfter=10
    )

    # Content
    content = []

    # Title
    title = Paragraph("Daily Debtors Report - Morning Meeting", title_style)
    content.append(title)
    content.append(Spacer(1, 0.2*inch))

    # Timestamp
    timestamp = Paragraph(
        f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        styles['Normal']
    )
    content.append(timestamp)
    content.append(Spacer(1, 0.2*inch))

    # PAGE 1: Top 10 Debtors
    content.append(Paragraph("Top 10 Debtors by Balance", heading_style))

    # Get top 10 by balance
    top10 = df.nlargest(10, 'Balance')

    # Prepare table data
    table_data = [[
        'Account',
        'Customer Name',
        'Balance (R)',
        'Credit Limit (R)',
        'Utilization %',
        'Avg Days',
        'Status'
    ]]

    # Track row indices for coloring status cells
    row_colors = []

    for idx, (_, row) in enumerate(top10.iterrows(), start=1):
        # Determine status color
        if '🔴' in row['Traffic_Light'] or 'Red' in row['Traffic_Light']:
            status_text = 'Red'
            row_colors.append((idx, 'red'))
        elif '🟡' in row['Traffic_Light'] or 'Yellow' in row['Traffic_Light']:
            status_text = 'Yellow'
            row_colors.append((idx, 'yellow'))
        elif '🟢' in row['Traffic_Light'] or 'Green' in row['Traffic_Light']:
            status_text = 'Green'
            row_colors.append((idx, 'green'))
        else:
            status_text = 'Gray'
            row_colors.append((idx, 'gray'))

        table_data.append([
            str(row.get('Account', 'N/A')),
            str(row.get('Name', 'N/A'))[:30],  # More space for customer name
            f"{row['Balance']:,.0f}",
            f"{row['Credit_Limit']:,.0f}",
            f"{row['Utilization_Pct']:.1f}%" if row['Credit_Limit'] > 0 else 'N/A',
            f"{int(row['Avg_Days_Pay'])} d",
            status_text
        ])

    # Create table
    table = Table(table_data, colWidths=[0.7*inch, 1.8*inch, 0.9*inch, 0.9*inch, 0.8*inch, 0.7*inch, 0.7*inch])

    # Base table style
    style_commands = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (1, 1), (1, -1), 'LEFT'),  # Left-justify customer names
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('FONTSIZE', (1, 1), (1, -1), 7),  # Customer column even smaller
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]

    # Add colored backgrounds for status cells
    for row_idx, color in row_colors:
        if color == 'red':
            style_commands.append(('BACKGROUND', (6, row_idx), (6, row_idx), colors.HexColor('#e74c3c')))
            style_commands.append(('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.white))
        elif color == 'yellow':
            style_commands.append(('BACKGROUND', (6, row_idx), (6, row_idx), colors.HexColor('#f39c12')))
            style_commands.append(('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.white))
        elif color == 'green':
            style_commands.append(('BACKGROUND', (6, row_idx), (6, row_idx), colors.HexColor('#2ecc71')))
            style_commands.append(('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.white))
        else:  # gray
            style_commands.append(('BACKGROUND', (6, row_idx), (6, row_idx), colors.HexColor('#95a5a6')))
            style_commands.append(('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.white))

    table.setStyle(TableStyle(style_commands))

    content.append(table)
    content.append(Spacer(1, 0.2*inch))

    # Legend for Top 10
    top10_legend = Paragraph(
        "<b>Traffic Light Legend:</b> "
        "● Red = Over limit (>100%) | "
        "● Yellow = Near limit (90-100%) | "
        "● Green = Within limit (<90%) | "
        "● Gray = No credit limit set",
        styles['Normal']
    )
    content.append(top10_legend)
    content.append(Spacer(1, 0.3*inch))

    # Critical Risk Report
    content.append(Paragraph("Critical Risk Report", heading_style))

    # Over Limit accounts
    over_limit = df[df['Risk_Category'] == 'Over Limit']
    near_limit = df[df['Risk_Category'] == 'Near Limit']

    risk_table_data = [[
        'Account',
        'Customer Name',
        'Balance (R)',
        'Credit Limit (R)',
        'Over Limit (R)',
        'Status'
    ]]

    # Track row indices for coloring
    risk_row_colors = []
    row_idx = 1

    for _, row in over_limit.head(10).iterrows():
        over_amount = row['Balance'] - row['Credit_Limit']
        risk_table_data.append([
            str(row.get('Account', 'N/A')),
            str(row.get('Name', 'N/A'))[:30],
            f"{row['Balance']:,.0f}",
            f"{row['Credit_Limit']:,.0f}",
            f"{over_amount:,.0f}",
            'Red'
        ])
        risk_row_colors.append((row_idx, 'red'))
        row_idx += 1

    for _, row in near_limit.head(5).iterrows():
        risk_table_data.append([
            str(row.get('Account', 'N/A')),
            str(row.get('Name', 'N/A'))[:30],
            f"{row['Balance']:,.0f}",
            f"{row['Credit_Limit']:,.0f}",
            'Near',
            'Yellow'
        ])
        risk_row_colors.append((row_idx, 'yellow'))
        row_idx += 1

    risk_table = Table(risk_table_data, colWidths=[0.7*inch, 1.8*inch, 0.9*inch, 0.9*inch, 0.9*inch, 0.7*inch])

    # Base risk table style
    risk_style_commands = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (1, 1), (1, -1), 'LEFT'),  # Left-justify customer names
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('FONTSIZE', (1, 1), (1, -1), 7),  # Customer column even smaller
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]

    # Add colored backgrounds for status cells
    for row_idx, color in risk_row_colors:
        if color == 'red':
            risk_style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#e74c3c')))
            risk_style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))
        elif color == 'yellow':
            risk_style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#f39c12')))
            risk_style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))

    risk_table.setStyle(TableStyle(risk_style_commands))

    content.append(risk_table)
    content.append(Spacer(1, 0.2*inch))

    # Summary
    summary_text = Paragraph(
        f"<b>Summary:</b> {len(over_limit)} accounts over limit | "
        f"{len(near_limit)} accounts near limit (90-100%) | "
        f"Total exposure: R {over_limit['Balance'].sum():,.0f}",
        styles['Normal']
    )
    content.append(summary_text)

    # PAGE 2: No-Credit-Limit Ratings
    content.append(PageBreak())
    content.append(Paragraph("No-Credit-Limit Customer Ratings", heading_style))

    # Filter to no-credit customers
    no_credit_df = df[df['Credit_Limit'] == 0].copy()
    no_credit_df = no_credit_df.sort_values('Avg_Days_Pay')

    nocredit_table_data = [[
        'Account',
        'Customer Name',
        'Balance (R)',
        'Avg Days to Pay',
        'Rating',
        'Status'
    ]]

    # Track row indices for coloring
    nocredit_row_colors = []

    for idx, (_, row) in enumerate(no_credit_df.head(20).iterrows(), start=1):
        # Determine status color
        if '🔴' in row['No_Credit_Traffic_Light'] or 'Red' in row['No_Credit_Traffic_Light']:
            status_text = 'Red'
            nocredit_row_colors.append((idx, 'red'))
        elif '🟡' in row['No_Credit_Traffic_Light'] or 'Yellow' in row['No_Credit_Traffic_Light']:
            status_text = 'Yellow'
            nocredit_row_colors.append((idx, 'yellow'))
        elif '🟢' in row['No_Credit_Traffic_Light'] or 'Green' in row['No_Credit_Traffic_Light']:
            status_text = 'Green'
            nocredit_row_colors.append((idx, 'green'))
        else:
            status_text = 'Gray'
            nocredit_row_colors.append((idx, 'gray'))

        nocredit_table_data.append([
            str(row.get('Account', 'N/A')),
            str(row.get('Name', 'N/A'))[:30],
            f"{row['Balance']:,.0f}",
            f"{int(row['Avg_Days_Pay'])} days",
            row['No_Credit_Rating'],
            status_text
        ])

    nocredit_table = Table(nocredit_table_data, colWidths=[0.7*inch, 2*inch, 0.9*inch, 1.1*inch, 0.6*inch, 0.7*inch])

    # Base nocredit table style
    nocredit_style_commands = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (1, 1), (1, -1), 'LEFT'),  # Left-justify customer names
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('FONTSIZE', (1, 1), (1, -1), 7),  # Customer column even smaller
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]

    # Add colored backgrounds for status cells
    for row_idx, color in nocredit_row_colors:
        if color == 'red':
            nocredit_style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#e74c3c')))
            nocredit_style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))
        elif color == 'yellow':
            nocredit_style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#f39c12')))
            nocredit_style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))
        elif color == 'green':
            nocredit_style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#2ecc71')))
            nocredit_style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))
        else:  # gray
            nocredit_style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#95a5a6')))
            nocredit_style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))

    nocredit_table.setStyle(TableStyle(nocredit_style_commands))

    content.append(nocredit_table)
    content.append(Spacer(1, 0.2*inch))

    # Rating Legend
    legend_text = Paragraph(
        "<b>Rating System:</b> "
        "A+ (<30 days) | A (30-45 days) | B (45-60 days) | C (60-90 days) | D (>90 days)<br/>"
        "<b>Traffic Lights:</b> "
        "🔴 Red (C/D - Slow payers) | 🟡 Yellow (B - Moderate) | 🟢 Green (A+/A - Fast payers)",
        styles['Normal']
    )
    content.append(legend_text)
    content.append(Spacer(1, 0.2*inch))

    # No-credit summary
    nocredit_summary = Paragraph(
        f"<b>Summary:</b> {len(no_credit_df)} customers without credit limits | "
        f"Total balance: R {no_credit_df['Balance'].sum():,.0f} | "
        f"Average payment: {int(no_credit_df['Avg_Days_Pay'].mean())} days",
        styles['Normal']
    )
    content.append(nocredit_summary)

    # Build PDF
    doc.build(content)
    logger.info(f"PDF report saved to {output_path}")


def export_csv(df):
    """
    Export debtors data to CSV files for daily meetings.

    Args:
        df: Debtors DataFrame with all calculations
    """
    # Top 10 Debtors
    top10_path = OUTPUT_DIR / "daily_top10_debtors.csv"
    top10 = df.nlargest(10, 'Balance')
    top10[[
        'Account', 'Name', 'Balance', 'Credit_Limit', 'Utilization_Pct',
        'Avg_Days_Pay', 'Risk_Category', 'Traffic_Light'
    ]].to_csv(top10_path, index=False)
    logger.info(f"Top 10 CSV exported to {top10_path}")

    # Critical Risk
    critical_path = OUTPUT_DIR / "daily_critical_risk.csv"
    critical = df[df['Risk_Category'].isin(['Over Limit', 'Near Limit'])]
    critical[[
        'Account', 'Name', 'Balance', 'Credit_Limit', 'Utilization_Pct',
        'Avg_Days_Pay', 'Risk_Category', 'Traffic_Light'
    ]].to_csv(critical_path, index=False)
    logger.info(f"Critical risk CSV exported to {critical_path}")

    # No-Credit Ratings
    nocredit_path = OUTPUT_DIR / "daily_nocredit_ratings.csv"
    nocredit = df[df['Credit_Limit'] == 0]
    nocredit[[
        'Account', 'Name', 'Balance', 'Avg_Days_Pay',
        'No_Credit_Rating', 'No_Credit_Traffic_Light'
    ]].to_csv(nocredit_path, index=False)
    logger.info(f"No-credit ratings CSV exported to {nocredit_path}")


def main():
    """Main execution function."""
    try:
        logger.info("=" * 80)
        logger.info("Starting Phase 5: Daily Debtors Report")
        logger.info("=" * 80)

        # Load data
        df = load_debtors_data()

        # Calculate credit utilization
        df = calculate_credit_utilization(df)

        # Calculate no-credit ratings
        df = calculate_nocredit_rating(df)

        # Export CSVs
        export_csv(df)

        # Generate PDF report
        reports_dir = OUTPUT_DIR / "reports"
        reports_dir.mkdir(exist_ok=True)
        pdf_path = reports_dir / "daily_debtors_report.pdf"
        generate_pdf_report(df, pdf_path)

        logger.info("=" * 80)
        logger.info("Daily Debtors Report Complete!")
        logger.info(f"  PDF: {pdf_path}")
        logger.info(f"  CSV Top 10: {OUTPUT_DIR / 'daily_top10_debtors.csv'}")
        logger.info(f"  CSV Critical: {OUTPUT_DIR / 'daily_critical_risk.csv'}")
        logger.info(f"  CSV No-Credit: {OUTPUT_DIR / 'daily_nocredit_ratings.csv'}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error in daily debtors report: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
