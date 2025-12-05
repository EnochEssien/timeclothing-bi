#!/usr/bin/env python3
"""
Phase 5: Daily Cash Flow Report for Morning Meetings
Time Clothing Business Analysis System

Drastically simplified - CF forecast ONLY (client requested).

Formula:
Total CF Exposure = Current Outstanding Debtors + Pipeline Orders Value
Pipeline = Orders where Status < 20 (incomplete)

Removes all 5 other analyses from Phase 2a cross-domain:
- Customer Creditworthiness vs Production Priority
- Delivery Risk Score
- Revenue at Risk
- Customer LTV
- Payment Performance by Floor

2-page report showing:
- Page 1: Top 20 customers by cash flow exposure with traffic lights
- Page 2: Monthly cash flow forecast (next 6 months)

Author: Time Clothing Analysis System
Date: 2025-11-23
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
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

# Constants
CURRENT_DATE = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)  # Current analysis date (today at midnight)

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "csvs"
ANALYSIS_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ANALYSIS_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_debtors_data():
    """
    Load debtors master to get current outstanding balances.

    Returns:
        DataFrame with Account, Name, Balance
    """
    debtors_path = DATA_DIR / "reference" / "master_data" / "debtors_master_file_listing.csv"

    if not debtors_path.exists():
        raise FileNotFoundError(f"Debtors file not found: {debtors_path}")

    logger.info(f"Loading debtors data from {debtors_path}")

    try:
        df = pd.read_csv(debtors_path, encoding='utf-8')
    except UnicodeDecodeError:
        df = pd.read_csv(debtors_path, encoding='latin-1')

    # Identify account, name, balance, and credit limit columns
    account_cols = [col for col in df.columns if 'account' in col.lower() and 'number' in col.lower()]
    name_cols = [col for col in df.columns if 'name' in col.lower()]
    balance_cols = [col for col in df.columns if 'balance' in col.lower()]
    credit_cols = [col for col in df.columns if 'credit' in col.lower() and 'limit' in col.lower()]

    if not balance_cols:
        raise ValueError("Could not find Balance column")

    # Use first match for each
    account_col = account_cols[0] if account_cols else 'Account number'
    name_col = name_cols[0] if name_cols else 'Name'
    balance_col = balance_cols[0]
    credit_col = credit_cols[0] if credit_cols else None

    # Rename to standard names
    df = df.rename(columns={
        account_col: 'Account',
        name_col: 'Name',
        balance_col: 'Balance'
    })
    if credit_col:
        df = df.rename(columns={credit_col: 'Credit_Limit'})

    # Convert to numeric
    df['Balance'] = pd.to_numeric(df['Balance'], errors='coerce').fillna(0)

    if 'Credit_Limit' in df.columns:
        df['Credit_Limit'] = pd.to_numeric(df['Credit_Limit'], errors='coerce').fillna(0)

    logger.info(f"Loaded {len(df)} customer records")
    return df[['Account', 'Name', 'Balance', 'Credit_Limit']] if 'Credit_Limit' in df.columns else df[['Account', 'Name', 'Balance']]


def load_orders_data():
    """
    Load orders.csv to get pipeline orders (Status < 20 = incomplete).

    Returns:
        DataFrame with orders including Debtor, Status, Order_Value
    """
    orders_path = DATA_DIR / "operations" / "current" / "orders.csv"

    if not orders_path.exists():
        raise FileNotFoundError(f"Orders file not found: {orders_path}")

    logger.info(f"Loading orders data from {orders_path}")

    try:
        df = pd.read_csv(orders_path, encoding='utf-8')
    except UnicodeDecodeError:
        df = pd.read_csv(orders_path, encoding='latin-1')

    # Calculate order value (Qty * Price)
    df['Qty ordered'] = pd.to_numeric(df['Qty ordered'], errors='coerce').fillna(0)
    df['Selling price'] = pd.to_numeric(df['Selling price'], errors='coerce').fillna(0)
    df['Order_Value'] = df['Qty ordered'] * df['Selling price']

    # Parse delivery date for month grouping (DD/MM/YY format - dayfirst=True)
    df['Delivery date'] = pd.to_datetime(df['Delivery date'], dayfirst=True, errors='coerce')

    logger.info(f"Loaded {len(df)} order records")
    return df


def calculate_cashflow_forecast(debtors_df, orders_df):
    """
    Calculate cash flow forecast = Current Balance + Pipeline Orders.

    Args:
        debtors_df: Debtors with current balance
        orders_df: Orders with order values

    Returns:
        DataFrame with CF forecast by customer
    """
    logger.info("Calculating cash flow forecast...")

    # Filter to incomplete orders (Status < 20)
    pipeline_orders = orders_df[orders_df['Status'] < 20].copy()

    logger.info(f"  Pipeline orders (Status < 20): {len(pipeline_orders)}")

    # Aggregate pipeline value by debtor
    pipeline_agg = pipeline_orders.groupby('Debtor').agg({
        'Order_Value': 'sum',
        'Delivery date': 'min'  # Earliest delivery date
    }).reset_index()

    pipeline_agg = pipeline_agg.rename(columns={
        'Order_Value': 'Pipeline_Value',
        'Delivery date': 'Next_Delivery'
    })

    # Merge with debtors to get current balance
    cf_df = debtors_df.merge(
        pipeline_agg,
        left_on='Account',
        right_on='Debtor',
        how='left'
    )

    # Fill missing pipeline values with 0
    cf_df['Pipeline_Value'] = cf_df['Pipeline_Value'].fillna(0)

    # Total CF exposure
    cf_df['Total_CF_Exposure'] = cf_df['Balance'] + cf_df['Pipeline_Value']

    # Traffic light based on credit limit (if available)
    if 'Credit_Limit' in cf_df.columns:
        def get_traffic_light(row):
            if row['Credit_Limit'] == 0:
                return '⚪ Gray'
            utilization = (row['Total_CF_Exposure'] / row['Credit_Limit']) * 100
            if utilization > 100:
                return '🔴 Red'
            elif utilization >= 90:
                return '🟡 Yellow'
            else:
                return '🟢 Green'

        cf_df['Traffic_Light'] = cf_df.apply(get_traffic_light, axis=1)
    else:
        cf_df['Traffic_Light'] = '⚪ Gray'

    # Sort by total exposure (highest first)
    cf_df = cf_df.sort_values('Total_CF_Exposure', ascending=False)

    logger.info(f"  Total current balance: R {cf_df['Balance'].sum():,.0f}")
    logger.info(f"  Total pipeline value: R {cf_df['Pipeline_Value'].sum():,.0f}")
    logger.info(f"  Total CF exposure: R {cf_df['Total_CF_Exposure'].sum():,.0f}")

    return cf_df


def calculate_monthly_rollup(orders_df):
    """
    Calculate monthly cash flow rollup based on delivery dates.

    Args:
        orders_df: Orders with delivery dates

    Returns:
        DataFrame with monthly totals
    """
    logger.info("Calculating monthly rollup...")

    # Filter to incomplete orders with valid delivery dates
    pipeline_orders = orders_df[
        (orders_df['Status'] < 20) &
        (orders_df['Delivery date'].notna())
    ].copy()

    # Extract month
    pipeline_orders['Delivery_Month'] = pipeline_orders['Delivery date'].dt.to_period('M')

    # Aggregate by month
    monthly = pipeline_orders.groupby('Delivery_Month').agg({
        'Order_Value': 'sum',
        'Order number': 'count'
    }).reset_index()

    monthly = monthly.rename(columns={
        'Order_Value': 'Expected_Revenue',
        'Order number': 'Order_Count'
    })

    # Convert Period to datetime for display
    monthly['Month'] = monthly['Delivery_Month'].dt.to_timestamp()

    # Sort by month
    monthly = monthly.sort_values('Month')

    logger.info(f"  Forecast across {len(monthly)} months")

    return monthly[['Month', 'Order_Count', 'Expected_Revenue']]


def generate_pdf_report(cf_df, monthly_df, output_path):
    """
    Generate 2-page PDF report for daily meetings.

    Page 1: Top 20 customers by cash flow exposure with traffic lights
    Page 2: Monthly cash flow forecast (next 6 months)

    Args:
        cf_df: Cash flow forecast by customer
        monthly_df: Monthly rollup
        output_path: Path to save PDF
    """
    logger.info("Generating daily cash flow PDF report...")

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
    title = Paragraph("Daily Cash Flow Forecast - Morning Meeting", title_style)
    content.append(title)
    content.append(Spacer(1, 0.2*inch))

    # Timestamp
    timestamp = Paragraph(
        f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')} | "
        f"<b>Formula:</b> Current Balance + Pipeline Orders (Status <20)",
        styles['Normal']
    )
    content.append(timestamp)
    content.append(Spacer(1, 0.2*inch))

    # Top 20 Customers by CF Exposure
    content.append(Paragraph("Top 20 Customers by Cash Flow Exposure", heading_style))

    table_data = [[
        'Account',
        'Customer Name',
        'Current Balance (R)',
        'Pipeline Value (R)',
        'Total CF Exposure (R)',
        'Status'
    ]]

    # Track row indices for coloring status cells
    row_colors = []

    for idx, (_, row) in enumerate(cf_df.head(20).iterrows(), start=1):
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
            f"{row['Pipeline_Value']:,.0f}",
            f"{row['Total_CF_Exposure']:,.0f}",
            status_text
        ])

    # Create table
    table = Table(table_data, colWidths=[0.7*inch, 1.8*inch, 1.2*inch, 1.1*inch, 1.3*inch, 0.7*inch])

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
            style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#e74c3c')))
            style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))
        elif color == 'yellow':
            style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#f39c12')))
            style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))
        elif color == 'green':
            style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#2ecc71')))
            style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))
        else:  # gray
            style_commands.append(('BACKGROUND', (5, row_idx), (5, row_idx), colors.HexColor('#95a5a6')))
            style_commands.append(('TEXTCOLOR', (5, row_idx), (5, row_idx), colors.white))

    table.setStyle(TableStyle(style_commands))

    content.append(table)
    content.append(Spacer(1, 0.2*inch))

    # Legend for Cash Flow Exposure
    cf_legend = Paragraph(
        "<b>Traffic Light Legend:</b> "
        "● Red = Over credit limit (>100%) | "
        "● Yellow = Near limit (90-100%) | "
        "● Green = Within limit (<90%) | "
        "● Gray = No credit limit set",
        styles['Normal']
    )
    content.append(cf_legend)

    # PAGE 2: Monthly Cash Flow Forecast
    content.append(PageBreak())

    # Determine how many months to show based on available data
    num_months = len(monthly_df)
    month_label = f"Monthly Cash Flow Forecast ({num_months} months)" if num_months > 0 else "Monthly Cash Flow Forecast"

    content.append(Paragraph(month_label, heading_style))
    content.append(Spacer(1, 0.2*inch))

    monthly_table_data = [[
        'Month',
        'Order Count',
        'Expected Revenue (R)'
    ]]

    for _, row in monthly_df.iterrows():  # All available months
        monthly_table_data.append([
            row['Month'].strftime('%B %Y'),
            str(int(row['Order_Count'])),
            f"{row['Expected_Revenue']:,.0f}"
        ])

    monthly_table = Table(monthly_table_data, colWidths=[2*inch, 1.5*inch, 2*inch])

    monthly_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))

    content.append(monthly_table)
    content.append(Spacer(1, 0.2*inch))

    # Summary
    total_balance = cf_df['Balance'].sum()
    total_pipeline = cf_df['Pipeline_Value'].sum()
    total_cf = cf_df['Total_CF_Exposure'].sum()

    summary_text = Paragraph(
        f"<b>Grand Total:</b> Current Balance: R {total_balance:,.0f} | "
        f"Pipeline: R {total_pipeline:,.0f} | "
        f"<b>Total CF Exposure: R {total_cf:,.0f}</b>",
        styles['Normal']
    )
    content.append(summary_text)

    # Build PDF
    doc.build(content)
    logger.info(f"PDF report saved to {output_path}")


def export_csv(cf_df):
    """
    Export cash flow forecast to CSV.

    Args:
        cf_df: Cash flow forecast DataFrame
    """
    output_path = OUTPUT_DIR / "daily_cashflow_forecast.csv"

    export_cols = [
        'Account', 'Name', 'Balance', 'Pipeline_Value',
        'Total_CF_Exposure', 'Traffic_Light'
    ]

    # Filter to columns that exist
    export_cols = [col for col in export_cols if col in cf_df.columns]

    cf_df[export_cols].to_csv(output_path, index=False)
    logger.info(f"CSV exported to {output_path}")


def main():
    """Main execution function."""
    try:
        logger.info("=" * 80)
        logger.info("Starting Phase 5: Daily Cash Flow Report")
        logger.info("=" * 80)

        # Load data
        debtors_df = load_debtors_data()
        orders_df = load_orders_data()

        # Calculate cash flow forecast
        cf_df = calculate_cashflow_forecast(debtors_df, orders_df)

        # Calculate monthly rollup
        monthly_df = calculate_monthly_rollup(orders_df)

        # Export CSV
        export_csv(cf_df)

        # Generate PDF report
        reports_dir = OUTPUT_DIR / "reports"
        reports_dir.mkdir(exist_ok=True)
        pdf_path = reports_dir / "daily_cashflow_report.pdf"
        generate_pdf_report(cf_df, monthly_df, pdf_path)

        logger.info("=" * 80)
        logger.info("Daily Cash Flow Report Complete!")
        logger.info(f"  PDF: {pdf_path}")
        logger.info(f"  CSV: {OUTPUT_DIR / 'daily_cashflow_forecast.csv'}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error in daily cash flow report: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
