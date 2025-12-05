#!/usr/bin/env python3
"""
Phase 3: Delivery Date Estimation Analysis
Time Clothing Business Analysis System

This module compares ERP promised delivery dates against realistic production-based
completion dates to identify delivery risks and forecast cash flow.

Business Logic:
- Deviation = ERP_Expected_Delivery - Estimated_Delivery
- Negative deviation = RISK (delivery will be late)
- Positive deviation = SAFE (delivery will be early)
- Red Flags: Late >10 days, FIFO >14 days, ERP date missed
- Cash Flow: Invoice Date = Delivery + 37 days, Invoice Value = Qty × Price × 1.15 (VAT)

Author: Time Clothing Analysis System
Date: 2025-11-19
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, timedelta
from pathlib import Path
import logging
from typing import Tuple, Dict, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
)
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
CURRENT_DATE = datetime(2025, 10, 31)  # Client's anchor date
CURRENT_MONDAY = datetime(2025, 10, 27)  # Week of October 27, 2025
INVOICE_DELAY_DAYS = 37  # Days from delivery to invoice
VAT_RATE = 1.15  # 15% VAT
IN_PRODUCTION_STATUS = 15  # Status >= 15 means in production
IN_PRODUCTION_DURATION = 3  # Days to complete in-production orders

# File paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "csvs"
ANALYSIS_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ANALYSIS_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_production_schedule() -> pd.DataFrame:
    """
    Load Phase 2 production schedule output.

    Returns:
        DataFrame with production schedule including End_Date
    """
    schedule_path = OUTPUT_DIR / "production_schedule.csv"

    if not schedule_path.exists():
        raise FileNotFoundError(
            f"Production schedule not found: {schedule_path}\n"
            "Please run Phase 2 (production_scheduling.py) first."
        )

    logger.info(f"Loading production schedule from {schedule_path}")
    df = pd.read_csv(schedule_path)

    # Parse dates (production schedule already in YYYY-MM-DD format)
    df['Start_Date'] = pd.to_datetime(df['Start_Date'], errors='coerce')
    df['End_Date'] = pd.to_datetime(df['End_Date'], errors='coerce')
    df['Order_Date'] = pd.to_datetime(df['Order_Date'], errors='coerce')

    logger.info(f"Loaded {len(df)} orders from production schedule")
    return df


def load_orders_data() -> pd.DataFrame:
    """
    Load orders.csv with ERP delivery dates.

    Returns:
        DataFrame with orders including ERP delivery date (Column 3)
    """
    orders_path = DATA_DIR / "operations" / "current" / "orders.csv"

    if not orders_path.exists():
        raise FileNotFoundError(f"Orders file not found: {orders_path}")

    logger.info(f"Loading orders data from {orders_path}")

    # Try UTF-8 first, fall back to latin-1 if needed
    try:
        df = pd.read_csv(orders_path, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed, trying latin-1")
        df = pd.read_csv(orders_path, encoding='latin-1')

    # Parse dates (DD/MM/YY format - dayfirst=True)
    date_columns = ['Order date', 'Delivery date']
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], dayfirst=True, errors='coerce')

    # Create composite Order_ID to match Phase 2
    df['Order_ID'] = df['Order number'].astype(str) + '-' + df['Order line'].astype(str)

    logger.info(f"Loaded {len(df)} orders from orders.csv")
    return df


def calculate_delivery_deviations(
    schedule_df: pd.DataFrame,
    orders_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Calculate delivery date deviations between ERP promises and realistic estimates.

    Args:
        schedule_df: Production schedule from Phase 2 (contains End_Date)
        orders_df: Orders data with ERP delivery dates

    Returns:
        DataFrame with deviation analysis
    """
    logger.info("Calculating delivery deviations...")

    # Aggregate schedule to get final End_Date per Order_ID
    # (schedule has multiple rows per order for multi-day production)
    schedule_agg = schedule_df.groupby('Order_ID').agg({
        'Order_Number': 'first',
        'Order_Line': 'first',
        'Order_Date': 'first',
        'Floor': 'first',
        'Floor_Description': 'first',
        'Status': 'first',
        'Qty_Ordered': 'first',
        'Daily_Capacity': 'first',
        'Production_Days': 'first',
        'Start_Date': 'min',  # First day of production
        'End_Date': 'max',    # Final day of production (COMPLETION DATE)
        'Queue_Position': 'first',
        'Selling_Price': 'first',
        'Order_Value': 'first'
    }).reset_index()

    # Merge with orders to get ERP delivery dates
    # De-duplicate orders_df first (it has multiple rows per Order_ID)
    orders_dedup = orders_df[['Order_ID', 'Delivery date', 'Order complete']].drop_duplicates(subset=['Order_ID'])

    merged = schedule_agg.merge(
        orders_dedup,
        on='Order_ID',
        how='left'
    )

    # Estimated Delivery = End_Date from Phase 2 schedule (FINAL completion date)
    merged['Estimated_Delivery'] = merged['End_Date']

    # ERP Expected Delivery from orders.csv Column 3
    merged['ERP_Delivery'] = merged['Delivery date']

    # Calculate Deviation (days)
    # Positive = Early (good), Negative = Late (risk)
    merged['Deviation_days'] = (
        (merged['ERP_Delivery'] - merged['Estimated_Delivery']).dt.days
    )

    # Calculate days to completion from current date
    merged['Days_to_Completion'] = (
        (merged['Estimated_Delivery'] - CURRENT_DATE).dt.days
    )

    # Add delivery status
    merged['Delivery_Status'] = merged['Deviation_days'].apply(
        lambda x: 'Early' if x > 0 else ('On Time' if x == 0 else 'Late')
    )

    logger.info(f"Calculated deviations for {len(merged)} orders")
    logger.info(f"  Early: {len(merged[merged['Delivery_Status'] == 'Early'])}")
    logger.info(f"  On Time: {len(merged[merged['Delivery_Status'] == 'On Time'])}")
    logger.info(f"  Late: {len(merged[merged['Delivery_Status'] == 'Late'])}")

    return merged


def classify_red_flags(deviation_df: pd.DataFrame) -> pd.DataFrame:
    """
    Classify orders with delivery risks (red flags).

    Red Flag Types:
    1. Late >10 days: Deviation < -10
    2. FIFO >14 days: Queued orders with >14 days to completion
    3. ERP date missed: Not complete and ERP date is in the past

    Args:
        deviation_df: DataFrame with deviation calculations

    Returns:
        DataFrame with red flag classifications
    """
    logger.info("Classifying red flags...")

    red_flags = []

    for _, row in deviation_df.iterrows():
        flags = []

        # Red Flag 1: Late >10 days
        if row['Deviation_days'] < -10:
            flags.append('Late >10 days')

        # Red Flag 2: FIFO >14 days (queued orders only)
        if row['Status'] < IN_PRODUCTION_STATUS and row['Days_to_Completion'] > 14:
            flags.append('FIFO >14 days')

        # Red Flag 3: ERP date missed
        if row['Order complete'] == 'N' and row['ERP_Delivery'] < CURRENT_DATE:
            flags.append('ERP date missed')

        if flags:
            red_flags.append({
                'Order_ID': row['Order_ID'],
                'Floor': row['Floor'],
                'Status': row['Status'],
                'Queue_Position': row['Queue_Position'],
                'ERP_Delivery': row['ERP_Delivery'],
                'Estimated_Delivery': row['Estimated_Delivery'],
                'Deviation_days': row['Deviation_days'],
                'Days_to_Completion': row['Days_to_Completion'],
                'Red_Flag_Type': ', '.join(flags),
                'Flag_Count': len(flags),
                'Order_Value': row['Order_Value']
            })

    red_flags_df = pd.DataFrame(red_flags)

    if len(red_flags_df) > 0:
        logger.info(f"Identified {len(red_flags_df)} orders with red flags")
        for flag_type in ['Late >10 days', 'FIFO >14 days', 'ERP date missed']:
            count = len(red_flags_df[red_flags_df['Red_Flag_Type'].str.contains(flag_type)])
            logger.info(f"  {flag_type}: {count}")
    else:
        logger.info("No red flags identified")

    return red_flags_df


def calculate_line_summary(deviation_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate line-level delivery performance summary.

    Args:
        deviation_df: DataFrame with deviation calculations

    Returns:
        DataFrame with line-level metrics
    """
    logger.info("Calculating line-level summary...")

    summary = deviation_df.groupby('Floor').agg({
        'Order_ID': 'count',
        'Deviation_days': ['mean', 'min', 'max', 'std'],
        'Order_Value': 'sum',
        'Days_to_Completion': 'mean'
    }).reset_index()

    # Flatten column names
    summary.columns = [
        'Floor', 'Total_Orders', 'Avg_Deviation', 'Min_Deviation',
        'Max_Deviation', 'Std_Deviation', 'Total_Value', 'Avg_Days_to_Completion'
    ]

    # Count delivery statuses
    status_counts = deviation_df.groupby(['Floor', 'Delivery_Status']).size().unstack(fill_value=0)
    summary = summary.merge(status_counts, on='Floor', how='left')

    # Sort by average deviation (worst first)
    summary = summary.sort_values('Avg_Deviation')

    logger.info(f"Line summary calculated for {len(summary)} production lines")

    return summary


def calculate_cashflow_forecast(deviation_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Calculate cash flow forecast based on estimated delivery dates.

    Invoice Date = Estimated Delivery + 37 days
    Invoice Value = Quantity × Unit Price × 1.15 (VAT)

    Args:
        deviation_df: DataFrame with deviation calculations

    Returns:
        Tuple of (daily_forecast, monthly_forecast)
    """
    logger.info("Calculating cash flow forecast...")

    # Calculate invoice dates and values
    cashflow = deviation_df.copy()
    cashflow['Invoice_Date'] = cashflow['Estimated_Delivery'] + timedelta(days=INVOICE_DELAY_DAYS)
    cashflow['Invoice_Value'] = cashflow['Order_Value'] * VAT_RATE

    # Daily forecast
    daily = cashflow.groupby('Invoice_Date').agg({
        'Order_ID': 'count',
        'Invoice_Value': 'sum'
    }).reset_index()
    daily.columns = ['Invoice_Date', 'Order_Count', 'Total_Invoice_Value']
    daily = daily.sort_values('Invoice_Date')

    # Add cumulative
    daily['Cumulative_Value'] = daily['Total_Invoice_Value'].cumsum()

    # Monthly forecast
    cashflow['Invoice_Month'] = cashflow['Invoice_Date'].dt.to_period('M')
    monthly = cashflow.groupby('Invoice_Month').agg({
        'Order_ID': 'count',
        'Invoice_Value': 'sum'
    }).reset_index()
    monthly.columns = ['Month', 'Order_Count', 'Total_Invoice_Value']
    monthly['Month'] = monthly['Month'].astype(str)

    logger.info(f"Cash flow forecast: {len(daily)} days, {len(monthly)} months")
    logger.info(f"Total forecasted value: R{monthly['Total_Invoice_Value'].sum():,.2f}")

    return daily, monthly


def create_visualizations(
    deviation_df: pd.DataFrame,
    line_summary_df: pd.DataFrame,
    red_flags_df: pd.DataFrame,
    daily_cashflow_df: pd.DataFrame
) -> List[Path]:
    """
    Create visualization charts for delivery analysis.

    Returns:
        List of paths to saved chart images
    """
    logger.info("Creating visualizations...")

    chart_paths = []

    # Set style
    sns.set_style("whitegrid")
    plt.rcParams['figure.figsize'] = (10, 6)

    # 1. Deviation Histogram
    fig, ax = plt.subplots(figsize=(10, 6))
    deviation_df['Deviation_days'].hist(bins=50, ax=ax, color='steelblue', edgecolor='black')
    ax.axvline(0, color='red', linestyle='--', linewidth=2, label='On Time')
    ax.axvline(-10, color='orange', linestyle='--', linewidth=1.5, label='Late >10 days threshold')
    ax.set_xlabel('Deviation (days)', fontsize=12)
    ax.set_ylabel('Order Count', fontsize=12)
    ax.set_title('Delivery Date Deviation Distribution', fontsize=14, fontweight='bold')
    ax.legend()
    ax.grid(alpha=0.3)

    chart_path = OUTPUT_DIR / "deviation_histogram.png"
    plt.tight_layout()
    plt.savefig(chart_path, dpi=300, bbox_inches='tight')
    plt.close()
    chart_paths.append(chart_path)
    logger.info(f"Saved: {chart_path}")

    # 2. Line Deviation Comparison
    fig, ax = plt.subplots(figsize=(10, 6))
    line_summary_sorted = line_summary_df.sort_values('Avg_Deviation')
    bars = ax.barh(line_summary_sorted['Floor'], line_summary_sorted['Avg_Deviation'])

    # Color bars: red for negative (late), green for positive (early)
    for i, bar in enumerate(bars):
        if line_summary_sorted.iloc[i]['Avg_Deviation'] < 0:
            bar.set_color('red')
        else:
            bar.set_color('green')

    ax.axvline(0, color='black', linestyle='-', linewidth=1)
    ax.set_xlabel('Average Deviation (days)', fontsize=12)
    ax.set_ylabel('Production Line', fontsize=12)
    ax.set_title('Average Delivery Deviation by Production Line', fontsize=14, fontweight='bold')
    ax.grid(axis='x', alpha=0.3)

    chart_path = OUTPUT_DIR / "line_deviation_comparison.png"
    plt.tight_layout()
    plt.savefig(chart_path, dpi=300, bbox_inches='tight')
    plt.close()
    chart_paths.append(chart_path)
    logger.info(f"Saved: {chart_path}")

    # 3. Red Flag Breakdown
    if len(red_flags_df) > 0:
        fig, ax = plt.subplots(figsize=(10, 6))

        # Count each flag type
        flag_counts = {}
        for flag_type in ['Late >10 days', 'FIFO >14 days', 'ERP date missed']:
            count = len(red_flags_df[red_flags_df['Red_Flag_Type'].str.contains(flag_type)])
            if count > 0:
                flag_counts[flag_type] = count

        colors_list = ['#d62728', '#ff7f0e', '#8c564b']
        ax.bar(flag_counts.keys(), flag_counts.values(), color=colors_list[:len(flag_counts)])
        ax.set_ylabel('Order Count', fontsize=12)
        ax.set_title('Red Flag Classification Breakdown', fontsize=14, fontweight='bold')
        ax.grid(axis='y', alpha=0.3)
        plt.xticks(rotation=15, ha='right')

        chart_path = OUTPUT_DIR / "red_flag_breakdown.png"
        plt.tight_layout()
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        plt.close()
        chart_paths.append(chart_path)
        logger.info(f"Saved: {chart_path}")

    # 4. Cash Flow Timeline
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(daily_cashflow_df['Invoice_Date'],
            daily_cashflow_df['Cumulative_Value'] / 1_000_000,
            color='green', linewidth=2)
    ax.fill_between(daily_cashflow_df['Invoice_Date'],
                     0,
                     daily_cashflow_df['Cumulative_Value'] / 1_000_000,
                     alpha=0.3, color='green')
    ax.set_xlabel('Invoice Date', fontsize=12)
    ax.set_ylabel('Cumulative Value (R millions)', fontsize=12)
    ax.set_title('Projected Cash Flow Timeline', fontsize=14, fontweight='bold')
    ax.grid(alpha=0.3)
    plt.xticks(rotation=45)

    chart_path = OUTPUT_DIR / "cashflow_timeline.png"
    plt.tight_layout()
    plt.savefig(chart_path, dpi=300, bbox_inches='tight')
    plt.close()
    chart_paths.append(chart_path)
    logger.info(f"Saved: {chart_path}")

    # 5. Deviation vs Queue Position Scatter
    fig, ax = plt.subplots(figsize=(10, 6))

    # Color by floor
    floors = deviation_df['Floor'].unique()
    colors_map = plt.cm.get_cmap('tab10', len(floors))

    for i, floor in enumerate(floors):
        floor_data = deviation_df[deviation_df['Floor'] == floor]
        ax.scatter(floor_data['Queue_Position'],
                  floor_data['Deviation_days'],
                  label=floor,
                  alpha=0.6,
                  s=50,
                  color=colors_map(i))

    ax.axhline(0, color='black', linestyle='-', linewidth=1)
    ax.axhline(-10, color='red', linestyle='--', linewidth=1, alpha=0.7)
    ax.set_xlabel('Queue Position', fontsize=12)
    ax.set_ylabel('Deviation (days)', fontsize=12)
    ax.set_title('Delivery Deviation vs Queue Position', fontsize=14, fontweight='bold')
    ax.legend(title='Production Line', bbox_to_anchor=(1.05, 1), loc='upper left')
    ax.grid(alpha=0.3)

    chart_path = OUTPUT_DIR / "deviation_vs_queue_position.png"
    plt.tight_layout()
    plt.savefig(chart_path, dpi=300, bbox_inches='tight')
    plt.close()
    chart_paths.append(chart_path)
    logger.info(f"Saved: {chart_path}")

    logger.info(f"Created {len(chart_paths)} visualizations")
    return chart_paths


def generate_pdf_report(
    deviation_df: pd.DataFrame,
    line_summary_df: pd.DataFrame,
    red_flags_df: pd.DataFrame,
    daily_cashflow_df: pd.DataFrame,
    monthly_cashflow_df: pd.DataFrame,
    chart_paths: List[Path]
) -> Path:
    """
    Generate comprehensive PDF report for delivery estimation analysis.

    Returns:
        Path to generated PDF file
    """
    logger.info("Generating PDF report...")

    # Create PDF filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d")
    pdf_path = OUTPUT_DIR / f"delivery_estimation_report_{timestamp}.pdf"

    # Create document
    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
    story = []
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1f4788'),
        spaceAfter=30,
        alignment=TA_CENTER
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#1f4788'),
        spaceAfter=12,
        spaceBefore=12
    )

    # Title Page
    story.append(Spacer(1, 2*inch))
    story.append(Paragraph("Delivery Date Estimation", title_style))
    story.append(Paragraph("Time Clothing Business Analysis", styles['Heading2']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph(f"Report Date: {datetime.now().strftime('%B %d, %Y')}", styles['Normal']))
    story.append(Paragraph(f"Analysis Date: {CURRENT_DATE.strftime('%B %d, %Y')}", styles['Normal']))
    story.append(PageBreak())

    # Page 1: Executive Summary
    story.append(Paragraph("Executive Summary", heading_style))

    total_orders = len(deviation_df)
    late_orders = len(deviation_df[deviation_df['Delivery_Status'] == 'Late'])
    early_orders = len(deviation_df[deviation_df['Delivery_Status'] == 'Early'])
    on_time_orders = len(deviation_df[deviation_df['Delivery_Status'] == 'On Time'])
    avg_deviation = deviation_df['Deviation_days'].mean()
    worst_deviation = deviation_df['Deviation_days'].min()
    total_value = deviation_df['Order_Value'].sum()
    red_flag_count = len(red_flags_df)

    summary_data = [
        ['Metric', 'Value'],
        ['Total Orders Analyzed', f'{total_orders:,}'],
        ['Late Orders (Risk)', f'{late_orders:,} ({late_orders/total_orders*100:.1f}%)'],
        ['Early Orders', f'{early_orders:,} ({early_orders/total_orders*100:.1f}%)'],
        ['On Time Orders', f'{on_time_orders:,} ({on_time_orders/total_orders*100:.1f}%)'],
        ['Average Deviation', f'{avg_deviation:.1f} days'],
        ['Worst Deviation', f'{worst_deviation:.0f} days'],
        ['Total Order Value', f'R{total_value:,.2f}'],
        ['Red Flags Identified', f'{red_flag_count:,}']
    ]

    summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4788')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))

    story.append(summary_table)
    story.append(Spacer(1, 0.3*inch))

    # Key findings
    story.append(Paragraph("Key Findings:", styles['Heading3']))
    findings = [
        f"• {late_orders:,} orders ({late_orders/total_orders*100:.1f}%) are at risk of late delivery",
        f"• Average deviation is {avg_deviation:.1f} days ({'late' if avg_deviation < 0 else 'early'})",
        f"• Worst case: {worst_deviation:.0f} days late",
        f"• {red_flag_count:,} orders flagged with critical delivery risks",
        f"• Total value at risk: R{deviation_df[deviation_df['Delivery_Status']=='Late']['Order_Value'].sum():,.2f}"
    ]

    for finding in findings:
        story.append(Paragraph(finding, styles['Normal']))
        story.append(Spacer(1, 0.1*inch))

    story.append(PageBreak())

    # Page 2: Top 20 Worst Deviations
    story.append(Paragraph("Top 20 Worst Delivery Deviations", heading_style))

    worst_20 = deviation_df.nsmallest(20, 'Deviation_days')[
        ['Order_ID', 'Floor', 'Deviation_days', 'Days_to_Completion', 'Order_Value']
    ].copy()

    worst_20_data = [['Order ID', 'Line', 'Deviation\n(days)', 'Days to\nCompletion', 'Order Value']]
    for _, row in worst_20.iterrows():
        worst_20_data.append([
            row['Order_ID'],
            row['Floor'],
            f"{row['Deviation_days']:.0f}",
            f"{row['Days_to_Completion']:.0f}",
            f"R{row['Order_Value']:,.0f}"
        ])

    worst_table = Table(worst_20_data, colWidths=[1.5*inch, 0.7*inch, 0.9*inch, 0.9*inch, 1.2*inch])
    worst_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#d62728')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))

    story.append(worst_table)
    story.append(PageBreak())

    # Page 3: Line Performance Summary
    story.append(Paragraph("Production Line Performance Summary", heading_style))

    line_data = [['Line', 'Orders', 'Avg Dev\n(days)', 'Min Dev', 'Max Dev', 'Total Value']]
    for _, row in line_summary_df.iterrows():
        line_data.append([
            row['Floor'],
            f"{row['Total_Orders']:.0f}",
            f"{row['Avg_Deviation']:.1f}",
            f"{row['Min_Deviation']:.0f}",
            f"{row['Max_Deviation']:.0f}",
            f"R{row['Total_Value']:,.0f}"
        ])

    line_table = Table(line_data, colWidths=[0.8*inch, 0.8*inch, 0.9*inch, 0.8*inch, 0.8*inch, 1.3*inch])
    line_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f4788')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))

    story.append(line_table)
    story.append(Spacer(1, 0.3*inch))

    # Add line deviation chart
    if (OUTPUT_DIR / "line_deviation_comparison.png").exists():
        story.append(Image(str(OUTPUT_DIR / "line_deviation_comparison.png"), width=5*inch, height=3*inch))

    story.append(PageBreak())

    # Page 4: Red Flags Analysis
    story.append(Paragraph("Red Flags Analysis", heading_style))

    if len(red_flags_df) > 0:
        # Summary by flag type
        flag_summary_text = f"<b>Total Red Flags: {len(red_flags_df):,}</b><br/><br/>"
        for flag_type in ['Late >10 days', 'FIFO >14 days', 'ERP date missed']:
            count = len(red_flags_df[red_flags_df['Red_Flag_Type'].str.contains(flag_type)])
            flag_summary_text += f"• {flag_type}: {count:,} orders<br/>"

        story.append(Paragraph(flag_summary_text, styles['Normal']))
        story.append(Spacer(1, 0.2*inch))

        # Top 15 red flag orders
        story.append(Paragraph("Top 15 Critical Red Flag Orders:", styles['Heading3']))

        top_flags = red_flags_df.nsmallest(15, 'Deviation_days')
        flag_data = [['Order ID', 'Floor', 'Deviation', 'Flag Type', 'Value']]
        for _, row in top_flags.iterrows():
            flag_data.append([
                row['Order_ID'],
                row['Floor'],
                f"{row['Deviation_days']:.0f}",
                row['Red_Flag_Type'][:20] + '...' if len(row['Red_Flag_Type']) > 20 else row['Red_Flag_Type'],
                f"R{row['Order_Value']:,.0f}"
            ])

        flag_table = Table(flag_data, colWidths=[1.3*inch, 0.6*inch, 0.8*inch, 1.8*inch, 1*inch])
        flag_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#d62728')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))

        story.append(flag_table)

        # Add red flag breakdown chart
        if (OUTPUT_DIR / "red_flag_breakdown.png").exists():
            story.append(Spacer(1, 0.2*inch))
            story.append(Image(str(OUTPUT_DIR / "red_flag_breakdown.png"), width=5*inch, height=3*inch))
    else:
        story.append(Paragraph("No red flags identified - all orders within acceptable parameters.", styles['Normal']))

    story.append(PageBreak())

    # Page 5: Cash Flow Forecast
    story.append(Paragraph("Cash Flow Forecast", heading_style))

    story.append(Paragraph(f"<b>Forecast Period:</b> {daily_cashflow_df['Invoice_Date'].min().strftime('%Y-%m-%d')} to {daily_cashflow_df['Invoice_Date'].max().strftime('%Y-%m-%d')}", styles['Normal']))
    story.append(Paragraph(f"<b>Total Forecasted Revenue (incl. VAT):</b> R{monthly_cashflow_df['Total_Invoice_Value'].sum():,.2f}", styles['Normal']))
    story.append(Spacer(1, 0.2*inch))

    # Monthly forecast table
    story.append(Paragraph("Monthly Cash Flow Projection:", styles['Heading3']))

    monthly_data = [['Month', 'Order Count', 'Total Invoice Value']]
    for _, row in monthly_cashflow_df.iterrows():
        monthly_data.append([
            row['Month'],
            f"{row['Order_Count']:.0f}",
            f"R{row['Total_Invoice_Value']:,.2f}"
        ])

    monthly_table = Table(monthly_data, colWidths=[2*inch, 1.5*inch, 2*inch])
    monthly_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2ca02c')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]))

    story.append(monthly_table)

    # Add cash flow timeline chart
    if (OUTPUT_DIR / "cashflow_timeline.png").exists():
        story.append(Spacer(1, 0.2*inch))
        story.append(Image(str(OUTPUT_DIR / "cashflow_timeline.png"), width=6*inch, height=3.5*inch))

    story.append(PageBreak())

    # Page 6: Recommendations
    story.append(Paragraph("Recommendations", heading_style))

    recommendations = [
        "<b>1. Address Critical Late Orders:</b><br/>"
        f"Focus on the {len(red_flags_df[red_flags_df['Deviation_days'] < -10])} orders with >10 day delays. "
        "These represent the highest delivery risk and should be prioritized for expedited production.",

        "<b>2. Production Line Capacity Review:</b><br/>"
        f"Lines {', '.join(line_summary_df.nsmallest(3, 'Avg_Deviation')['Floor'].tolist())} show the worst average deviations. "
        "Consider capacity rebalancing or additional resources for these lines.",

        "<b>3. ERP Delivery Date Accuracy:</b><br/>"
        f"{len(red_flags_df[red_flags_df['Red_Flag_Type'].str.contains('ERP date missed')])} orders have already missed their ERP promised dates. "
        "Review ERP date-setting logic to improve initial estimates.",

        "<b>4. Customer Communication:</b><br/>"
        f"Proactively communicate with customers for the {late_orders} late orders. "
        "Provide realistic delivery estimates based on this analysis.",

        "<b>5. Queue Management:</b><br/>"
        f"{len(red_flags_df[red_flags_df['Red_Flag_Type'].str.contains('FIFO >14')])} orders in queue for >14 days. "
        "Review FIFO queue lengths and consider dynamic scheduling to reduce wait times.",

        "<b>6. Cash Flow Planning:</b><br/>"
        f"Expected revenue of R{monthly_cashflow_df['Total_Invoice_Value'].sum():,.2f} over the forecast period. "
        "Factor in late deliveries when planning cash flow - delays will shift revenue recognition."
    ]

    for rec in recommendations:
        story.append(Paragraph(rec, styles['Normal']))
        story.append(Spacer(1, 0.2*inch))

    # Build PDF
    doc.build(story)
    logger.info(f"PDF report generated: {pdf_path}")

    return pdf_path


def main():
    """Main execution function for Phase 3: Delivery Date Estimation"""
    logger.info("="*60)
    logger.info("Phase 3: Delivery Date Estimation Analysis")
    logger.info("="*60)

    try:
        # Load data
        logger.info("\n1. Loading data...")
        schedule_df = load_production_schedule()
        orders_df = load_orders_data()

        # Calculate deviations
        logger.info("\n2. Calculating delivery deviations...")
        deviation_df = calculate_delivery_deviations(schedule_df, orders_df)

        # Classify red flags
        logger.info("\n3. Classifying red flags...")
        red_flags_df = classify_red_flags(deviation_df)

        # Calculate line summary
        logger.info("\n4. Calculating line-level summary...")
        line_summary_df = calculate_line_summary(deviation_df)

        # Calculate cash flow forecast
        logger.info("\n5. Calculating cash flow forecast...")
        daily_cashflow_df, monthly_cashflow_df = calculate_cashflow_forecast(deviation_df)

        # Export CSV files
        logger.info("\n6. Exporting CSV files...")

        # Full deviation analysis
        deviation_export = deviation_df[[
            'Order_ID', 'Floor', 'Status', 'Queue_Position',
            'Order_Date', 'ERP_Delivery', 'Estimated_Delivery',
            'Deviation_days', 'Delivery_Status', 'Days_to_Completion',
            'Order_Value'
        ]].copy()
        deviation_export.to_csv(OUTPUT_DIR / "delivery_deviation_analysis.csv", index=False)
        logger.info(f"  Exported: delivery_deviation_analysis.csv ({len(deviation_export)} rows)")

        # Top 20 worst
        worst_20 = deviation_df.nsmallest(20, 'Deviation_days')[[
            'Order_ID', 'Floor', 'Deviation_days', 'Days_to_Completion',
            'ERP_Delivery', 'Estimated_Delivery', 'Order_Value'
        ]]
        worst_20.to_csv(OUTPUT_DIR / "delivery_top_20_worst.csv", index=False)
        logger.info(f"  Exported: delivery_top_20_worst.csv ({len(worst_20)} rows)")

        # Line summary
        line_summary_df.to_csv(OUTPUT_DIR / "delivery_line_summary.csv", index=False)
        logger.info(f"  Exported: delivery_line_summary.csv ({len(line_summary_df)} rows)")

        # Red flags
        if len(red_flags_df) > 0:
            red_flags_df.to_csv(OUTPUT_DIR / "delivery_red_flags.csv", index=False)
            logger.info(f"  Exported: delivery_red_flags.csv ({len(red_flags_df)} rows)")

        # Cash flow forecasts
        daily_cashflow_df.to_csv(OUTPUT_DIR / "cashflow_forecast_daily.csv", index=False)
        logger.info(f"  Exported: cashflow_forecast_daily.csv ({len(daily_cashflow_df)} rows)")

        monthly_cashflow_df.to_csv(OUTPUT_DIR / "cashflow_forecast_monthly.csv", index=False)
        logger.info(f"  Exported: cashflow_forecast_monthly.csv ({len(monthly_cashflow_df)} rows)")

        # Create visualizations
        logger.info("\n7. Creating visualizations...")
        chart_paths = create_visualizations(
            deviation_df, line_summary_df, red_flags_df, daily_cashflow_df
        )

        # Generate PDF report
        logger.info("\n8. Generating PDF report...")
        pdf_path = generate_pdf_report(
            deviation_df, line_summary_df, red_flags_df,
            daily_cashflow_df, monthly_cashflow_df, chart_paths
        )

        # Summary
        logger.info("\n" + "="*60)
        logger.info("PHASE 3 COMPLETE")
        logger.info("="*60)
        logger.info(f"Total Orders Analyzed: {len(deviation_df):,}")
        logger.info(f"Late Orders (Risk): {len(deviation_df[deviation_df['Delivery_Status'] == 'Late']):,}")
        logger.info(f"Average Deviation: {deviation_df['Deviation_days'].mean():.1f} days")
        logger.info(f"Worst Deviation: {deviation_df['Deviation_days'].min():.0f} days")
        logger.info(f"Red Flags: {len(red_flags_df):,}")
        logger.info(f"Total Order Value: R{deviation_df['Order_Value'].sum():,.2f}")
        logger.info(f"\nOutputs saved to: {OUTPUT_DIR}")
        logger.info(f"PDF Report: {pdf_path.name}")
        logger.info("="*60)

    except Exception as e:
        logger.error(f"Error in Phase 3 execution: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
