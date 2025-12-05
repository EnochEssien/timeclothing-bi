#!/usr/bin/env python3
"""
Phase 5: Daily Delivery Report for Morning Meetings
Time Clothing Business Analysis System

Simplified 2-page report focused on:
- Tool 1: Pipeline List with customer names, ERP vs estimated dates (Red & Amber status only)
- Tool 2: Production Capacity Dashboard showing utilization and days until dry (60 days)

Red Flags:
- Late >10 days (delivery > 10 days after ERP promise)
- No Purchase Order + Due Date <3 weeks (NEW)
- FIFO >14 days (queue pushes completion >14 days from today)

Traffic Light Logic:
- 🔴 Red: Deviation < -10 days OR no PO <21 days
- 🟡 Yellow: Deviation -5 to -10 days OR PO missing >21 days
- 🟢 Green: Deviation >= -5 days AND PO present

Automatic Prerequisites:
- Automatically runs production_scheduling.py if production_schedule.csv doesn't exist
- No manual prerequisite execution required

Author: Time Clothing Analysis System
Date: 2025-11-23
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.dates as mdates
import seaborn as sns
from datetime import datetime, timedelta
from pathlib import Path
import logging
import subprocess
import sys
import warnings
from typing import Tuple, Dict, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, letter

# Suppress matplotlib font warnings (harmless - glyphs still display correctly)
warnings.filterwarnings('ignore', category=UserWarning, message='.*Glyph.*missing from font.*')
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
)
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

# Import working days calendar and factory closures from production_scheduling
import production_scheduling

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
IN_PRODUCTION_STATUS = 15  # Status >= 15 means in production
IN_PRODUCTION_DURATION = 3  # Days to complete in-production orders

# File paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "csvs"
ANALYSIS_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ANALYSIS_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# Date constants - will be set based on SFTP data timestamp
CURRENT_DATE = None
CURRENT_MONDAY = None


def get_sftp_data_date() -> datetime:
    """
    Get the date when SFTP data was last pulled by checking the modification time
    of the orders.csv file.

    Returns:
        datetime: Date when SFTP data was last synchronized
    """
    orders_file = DATA_DIR / "operations" / "current" / "orders.csv"

    if not orders_file.exists():
        logger.warning(f"Orders file not found: {orders_file}, using current date")
        return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    # Get file modification time
    mtime = orders_file.stat().st_mtime
    sftp_date = datetime.fromtimestamp(mtime).replace(hour=0, minute=0, second=0, microsecond=0)

    logger.info(f"SFTP data last pulled: {sftp_date.strftime('%Y-%m-%d %H:%M')}")
    return sftp_date


def ensure_production_schedule_exists() -> None:
    """
    Ensure production schedule exists by running production_scheduling.py if needed.

    This function checks if the production schedule CSV exists. If not, it automatically
    runs the production scheduling script to generate it. This ensures the daily delivery
    report can always run without manual prerequisite execution.
    """
    schedule_path = OUTPUT_DIR / "production_schedule.csv"

    if schedule_path.exists():
        logger.info("Production schedule found, skipping generation")
        return

    logger.warning("Production schedule not found, running production_scheduling.py...")

    # Get path to production scheduling script
    prod_scheduling_script = ANALYSIS_DIR / "production_scheduling.py"

    if not prod_scheduling_script.exists():
        raise FileNotFoundError(
            f"Production scheduling script not found: {prod_scheduling_script}\n"
            "Cannot generate required production schedule."
        )

    try:
        # Execute production scheduling script
        result = subprocess.run(
            [sys.executable, str(prod_scheduling_script)],
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Production scheduling failed with return code {result.returncode}\n"
                f"Error: {result.stderr}"
            )

        logger.info("✓ Production schedule generated successfully")

    except subprocess.TimeoutExpired:
        raise RuntimeError("Production scheduling timed out after 5 minutes")
    except Exception as e:
        raise RuntimeError(f"Failed to run production scheduling: {str(e)}")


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
            "This should not happen after ensure_production_schedule_exists() runs."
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
    Load orders.csv with ERP delivery dates and purchase order info.

    Returns:
        DataFrame with orders including ERP delivery date and PO (Column 20)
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


def load_debtors_data() -> pd.DataFrame:
    """
    Load debtors master to get customer names.

    Returns:
        DataFrame with Account and Name columns
    """
    debtors_path = DATA_DIR / "reference" / "master_data" / "debtors_master_file_listing.csv"

    if not debtors_path.exists():
        raise FileNotFoundError(f"Debtors file not found: {debtors_path}")

    logger.info(f"Loading debtors data from {debtors_path}")

    try:
        df = pd.read_csv(debtors_path, encoding='utf-8')
    except UnicodeDecodeError:
        df = pd.read_csv(debtors_path, encoding='latin-1')

    logger.info(f"Loaded {len(df)} customer records")

    # Rename columns for consistency
    if 'Account number' in df.columns:
        df = df.rename(columns={'Account number': 'Account'})

    return df[['Account', 'Name']]


def calculate_pipeline_data(
    schedule_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    debtors_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Calculate pipeline list with customer names, delivery dates, and red flags.

    Args:
        schedule_df: Production schedule from Phase 2
        orders_df: Orders data with ERP delivery dates and PO info
        debtors_df: Debtors master with customer names

    Returns:
        DataFrame with pipeline analysis including traffic lights
    """
    logger.info("Calculating pipeline data...")

    # Aggregate schedule to get final End_Date per Order_ID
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
        'Start_Date': 'min',
        'End_Date': 'max',  # Final completion date
        'Queue_Position': 'first',
        'Selling_Price': 'first',
        'Order_Value': 'first'
    }).reset_index()

    # De-duplicate orders_df
    orders_dedup = orders_df[[
        'Order_ID', 'Debtor', 'Name', 'Style code', 'Description',
        'Delivery date', 'Purchase order', 'Order complete'
    ]].drop_duplicates(subset=['Order_ID'])

    # Merge schedule with orders
    merged = schedule_agg.merge(
        orders_dedup,
        on='Order_ID',
        how='left'
    )

    # Merge with debtors to get customer names (in case orders.csv Name is missing)
    merged = merged.merge(
        debtors_df,
        left_on='Debtor',
        right_on='Account',
        how='left',
        suffixes=('', '_Debtor')
    )

    # Use debtor name if orders name is missing
    merged['Customer_Name'] = merged['Name'].fillna(merged['Name_Debtor'])

    # Calculate key metrics
    merged['Estimated_Delivery'] = merged['End_Date']
    merged['ERP_Delivery'] = merged['Delivery date']

    # Deviation (days): ERP - Estimated
    # Positive = Early (good), Negative = Late (risk)
    merged['Deviation_days'] = (
        (merged['ERP_Delivery'] - merged['Estimated_Delivery']).dt.days
    )

    # Days until ERP delivery date
    merged['Days_to_ERP_Due'] = (
        (merged['ERP_Delivery'] - CURRENT_DATE).dt.days
    )

    # Days until estimated completion
    merged['Days_to_Completion'] = (
        (merged['Estimated_Delivery'] - CURRENT_DATE).dt.days
    )

    # Check if Purchase Order is empty (Column 20)
    merged['PO_Missing'] = merged['Purchase order'].isna() | (merged['Purchase order'] == '')

    # Red Flag: No PO + Due Date <21 days
    merged['No_PO_Red_Flag'] = (
        merged['PO_Missing'] & (merged['Days_to_ERP_Due'] < 21)
    )

    # Red Flag: Late >10 days
    merged['Late_Red_Flag'] = merged['Deviation_days'] < -10

    # Red Flag: FIFO >14 days (completion more than 14 days out)
    merged['FIFO_Red_Flag'] = merged['Days_to_Completion'] > 14

    # Combined Red Flag
    merged['Has_Red_Flag'] = (
        merged['No_PO_Red_Flag'] | merged['Late_Red_Flag'] | merged['FIFO_Red_Flag']
    )

    # Traffic Light Logic - ONLY for delivery lateness (not PO status)
    def calculate_traffic_light(row):
        if row['Late_Red_Flag']:  # Late >10 days
            return '🔴 Red'
        elif -10 <= row['Deviation_days'] < -5:  # Borderline late (5-10 days)
            return '🟡 Yellow'
        else:  # On time or early
            return '🟢 Green'

    merged['Traffic_Light'] = merged.apply(calculate_traffic_light, axis=1)

    # PO Status - separate visual indicator
    def calculate_po_status(row):
        if row['PO_Missing']:
            return '❌'  # Red X for missing PO
        else:
            return '✓'   # Green checkmark for PO present

    merged['PO_Status'] = merged.apply(calculate_po_status, axis=1)

    # Contact Customer Flag
    merged['Contact_Customer'] = merged['Has_Red_Flag'] | (merged['Traffic_Light'] == '🟡 Yellow')

    logger.info(f"Pipeline analysis complete:")
    logger.info(f"  Red flags: {merged['Has_Red_Flag'].sum()}")
    logger.info(f"  No PO <3 weeks: {merged['No_PO_Red_Flag'].sum()}")
    logger.info(f"  Late >10 days: {merged['Late_Red_Flag'].sum()}")
    logger.info(f"  FIFO >14 days: {merged['FIFO_Red_Flag'].sum()}")

    return merged


def create_enhanced_gantt_chart(schedule_df: pd.DataFrame, output_path: Path, days_forward: int = 60):
    """
    Create enhanced timeline chart showing production capacity with fabric tier distribution.

    Instead of plotting 5,000+ individual order bars (which becomes unreadable),
    shows:
    - Continuous timeline of production capacity by line
    - Stacked fabric tier percentages over time (green/yellow/red zones)
    - Accurate "runs dry" markers showing when each line runs out of work
    - In-production orders as blue overlay

    Color Coding:
    - Green zone: Tier 1 (fabric in stock - ready to manufacture)
    - Yellow zone: Tier 2 (fabric on order - delayed start)
    - Red zone: Tier 3 (fabric not ordered - procurement needed)
    - Blue overlay: In production (Status >= 15)

    Args:
        schedule_df: Production schedule with Start_Date, End_Date, Floor, Fabric_Tier
        output_path: Path to save PNG
        days_forward: Number of days to forecast (default 60)
    """
    logger.info("Creating enhanced capacity timeline with fabric tier visualization...")

    # Define all internal production lines to show (L01-L05)
    # Note: L04 and L05 are combined into L05 for visualization (client request 2025-12-02)
    all_internal_lines = ['L01', 'L02', 'L03', 'L05']

    # Floor capacity map
    # L05 shows combined capacity: L04 (600/day) + L05 (400/day) = 1000/day
    floor_capacity_map = {
        'L01': 670,
        'L02': 300,
        'L03': 450,
        'L05': 1000  # Combined: L04 (600) + L05 (400)
    }

    # Filter to show only next N days (for chart visualization)
    end_filter_date = CURRENT_MONDAY + timedelta(days=days_forward)
    chart_data = schedule_df[
        (schedule_df['Start_Date'] < end_filter_date) &
        (schedule_df['Floor'].isin(all_internal_lines))
    ].copy()

    # Sort floors by utilization (most loaded first)
    floor_order = []
    for floor in all_internal_lines:
        floor_orders = chart_data[chart_data['Floor'] == floor]
        total_days = floor_orders['Production_Days'].sum() if len(floor_orders) > 0 else 0
        floor_order.append((floor, total_days))
    floor_order.sort(key=lambda x: x[1], reverse=True)
    floor_names = [f[0] for f in floor_order]
    floor_to_y = {floor: idx for idx, floor in enumerate(floor_names)}

    # Create figure with adequate height for readable labels
    fig, ax = plt.subplots(figsize=(8, 6.5))

    # VISUAL ENHANCEMENT: Add non-working day bands (weekends + factory closures)
    # Load working days calendar and factory closures
    working_days_set = production_scheduling.load_working_days_calendar()
    factory_closures = production_scheduling.load_factory_closures()

    # Create date range for chart
    date_range_start = CURRENT_MONDAY
    date_range_end = end_filter_date
    current_date = date_range_start

    # Track closure periods to add labels
    closure_periods = []
    for closure in factory_closures:
        try:
            closure_start = datetime.strptime(closure['start_date'], '%Y-%m-%d').date()
            closure_end = datetime.strptime(closure['end_date'], '%Y-%m-%d').date()
            if closure_start <= date_range_end.date() and closure_end >= date_range_start.date():
                closure_periods.append({
                    'start': max(closure_start, date_range_start.date()),
                    'end': min(closure_end, date_range_end.date()),
                    'name': closure.get('name', 'Factory Closed')
                })
        except Exception as e:
            logger.warning(f"Error parsing closure dates: {e}")

    # Draw non-working day bands (background layer - drawn first so production bars overlay)
    # Debug: log how many non-working days we find
    non_working_count = 0
    closure_count = 0

    # Debug: Check if we have working days data
    logger.info(f"Working days calendar loaded: {len(working_days_set)} working days")
    logger.info(f"Factory closures loaded: {len(factory_closures)} closures")
    logger.info(f"Closure periods in date range: {len(closure_periods)}")
    logger.info(f"Date range: {date_range_start.date()} to {date_range_end.date()}")

    while current_date <= date_range_end:
        current_date_obj = current_date.date() if hasattr(current_date, 'date') else current_date

        if current_date_obj not in working_days_set:
            non_working_count += 1

            # Check if this day is part of a factory closure
            is_closure = any(
                period['start'] <= current_date_obj <= period['end']
                for period in closure_periods
            )

            if is_closure:
                closure_count += 1

            # All non-working days use same gray color (weekends + factory closures)
            band_color = '#808080'  # Medium gray for all non-working days
            band_alpha = 0.25  # Subtle but visible

            # Draw vertical band for non-working day (zorder=1 so it's visible but behind bars at zorder=2)
            ax.axvspan(mdates.date2num(current_date),
                      mdates.date2num(current_date + timedelta(days=1)),
                      facecolor=band_color, alpha=band_alpha, zorder=1, linewidth=0, edgecolor='none')

        current_date += timedelta(days=1)

    logger.info(f"Drew {non_working_count} non-working day bands ({closure_count} closures, {non_working_count - closure_count} weekends)")

    # Helper function to draw bars only on working days (creates gaps for closures/weekends)
    def draw_working_days_bar(ax, y_pos, start_date_num, duration_days, working_days_set,
                              bar_height, color, alpha, edgecolor, linewidth, zorder):
        """
        Draw production bar segments only on working days, skipping non-working days.

        Args:
            ax: Matplotlib axis
            y_pos: Y position for bar
            start_date_num: Starting date as matplotlib date number
            duration_days: Total production days (working days only)
            working_days_set: Set of datetime.date objects that are working days
            bar_height, color, alpha, edgecolor, linewidth, zorder: Bar styling

        Returns:
            end_date_num: Ending date as matplotlib date number (after accounting for non-working days)
        """
        current_date = mdates.num2date(start_date_num).date()
        working_days_drawn = 0

        while working_days_drawn < duration_days:
            # Check if current date is a working day
            if current_date in working_days_set:
                # Draw a 1-day bar segment for this working day
                date_num = mdates.date2num(datetime.combine(current_date, datetime.min.time()))
                ax.barh(y_pos, 1.0, left=date_num,
                       height=bar_height, color=color, alpha=alpha,
                       edgecolor=edgecolor, linewidth=linewidth, zorder=zorder)
                working_days_drawn += 1

            # Move to next calendar day
            current_date += timedelta(days=1)

        # Return the ending date number (last working day drawn + 1)
        return mdates.date2num(datetime.combine(current_date, datetime.min.time()))

    # NEW APPROACH: Instead of plotting 5000+ individual bars, create stacked timeline zones
    # For each floor, show continuous timeline with fabric tier composition

    # Track days until dry for each floor (blue + green days)
    floor_dry_days = {}
    floor_tier_days = {}  # Store tier days for summary table

    for floor in floor_names:
        if floor not in floor_to_y:
            continue
        y_pos = floor_to_y[floor]

        floor_orders = chart_data[chart_data['Floor'] == floor].copy()

        # Special handling: Combine L04 and L05 into L05 for visualization
        if floor == 'L05':
            l04_orders = chart_data[chart_data['Floor'] == 'L04'].copy()
            floor_orders = pd.concat([floor_orders, l04_orders], ignore_index=True)

        if len(floor_orders) == 0:
            continue

        # Sort orders chronologically
        floor_orders = floor_orders.sort_values('Start_Date')

        # Separate orders by status and tier
        in_prod_orders = floor_orders[floor_orders['Status'] >= IN_PRODUCTION_STATUS].sort_values('Start_Date')
        queued_orders = floor_orders[floor_orders['Status'] < IN_PRODUCTION_STATUS].sort_values('Start_Date')

        # Group queued orders by tier (maintaining chronological order within each tier)
        tier1_orders = queued_orders[queued_orders['Fabric_Tier'] == 1]
        tier2_orders = queued_orders[queued_orders['Fabric_Tier'] == 2]
        tier3_orders = queued_orders[queued_orders['Fabric_Tier'] == 3]

        # Draw timeline segments END-TO-END (sequential workflow: blue → green → yellow → red)
        # Calculate total production days for each segment to create non-overlapping visualization
        bar_height = 0.6

        # Calculate production days for each tier
        blue_days = in_prod_orders['Fractional_Duration'].sum() if len(in_prod_orders) > 0 else 0
        green_days = tier1_orders['Fractional_Duration'].sum() if len(tier1_orders) > 0 else 0
        yellow_days = tier2_orders['Fractional_Duration'].sum() if len(tier2_orders) > 0 else 0
        red_days = tier3_orders['Fractional_Duration'].sum() if len(tier3_orders) > 0 else 0

        # Calculate days until dry: blue (in production) + green (fabric ready)
        # This is when the line runs out of work it can actually do
        floor_dry_days[floor] = int(round(blue_days + green_days))

        # Store tier days for summary table
        floor_tier_days[floor] = {
            'blue': int(round(blue_days)),
            'green': int(round(green_days)),
            'yellow': int(round(yellow_days)),
            'red': int(round(red_days))
        }

        # Start timeline from today
        current_x = mdates.date2num(CURRENT_MONDAY)

        # Segment 1: Blue (In Production) - happens NOW
        if blue_days > 0:
            blue_width_days = blue_days

            # Draw bar only on working days (creates gaps for closures/weekends)
            blue_end_num = draw_working_days_bar(
                ax, y_pos, current_x, blue_width_days, working_days_set,
                bar_height, '#3498db', 0.9, '#2c3e50', 0.5, 2
            )

            current_x = blue_end_num

        # Segment 2: Green (Tier 1 - fabric ready) - starts after blue ends
        if green_days > 0:
            green_width_days = green_days

            # Draw bar only on working days (creates gaps for closures/weekends)
            green_end_num = draw_working_days_bar(
                ax, y_pos, current_x, green_width_days, working_days_set,
                bar_height, '#27ae60', 0.8, '#1e8449', 1, 2
            )

            current_x = green_end_num

        # Segment 3: Yellow (Tier 2 - fabric on order) - starts after green ends
        if yellow_days > 0:
            yellow_width_days = yellow_days

            # Draw bar only on working days (creates gaps for closures/weekends)
            yellow_end_num = draw_working_days_bar(
                ax, y_pos, current_x, yellow_width_days, working_days_set,
                bar_height, '#f39c12', 0.8, '#d68910', 1, 2
            )

            current_x = yellow_end_num

        # Segment 4: Red (Tier 3 - fabric not ordered) - starts after yellow ends
        if red_days > 0:
            red_width_days = red_days

            # Draw bar only on working days (creates gaps for closures/weekends)
            red_end_num = draw_working_days_bar(
                ax, y_pos, current_x, red_width_days, working_days_set,
                bar_height, '#e74c3c', 0.8, '#c0392b', 1, 2
            )

    # "Runs dry" markers removed - keep chart clean and simple

    # Configure Y-axis with line info
    y_labels = []
    for floor in floor_names:
        capacity = floor_capacity_map.get(floor, 0)

        # Count in-production vs queued
        floor_orders = chart_data[chart_data['Floor'] == floor]

        # Special handling: Combine L04 and L05 into L05 for queued count
        if floor == 'L05':
            l04_orders = chart_data[chart_data['Floor'] == 'L04']
            floor_orders = pd.concat([floor_orders, l04_orders], ignore_index=True)

        in_prod = len(floor_orders[floor_orders.get('Status', 0) >= IN_PRODUCTION_STATUS])
        queued = len(floor_orders[floor_orders.get('Status', 0) < IN_PRODUCTION_STATUS])

        # Get days until dry (blue + green days calculated during bar drawing)
        days_until_dry = floor_dry_days.get(floor, 0)

        # Always show "Dry in Xd" indicator for all production lines
        # This helps with capacity planning regardless of how far out the date is
        label = f"{floor}\n{capacity}/day\n{queued} queued\n▸ Dry in {days_until_dry}d"
        y_labels.append(label)

    ax.set_yticks(range(len(floor_names)))
    ax.set_yticklabels(y_labels, fontsize=11)
    ax.set_ylim(-0.5, len(floor_names) - 0.5)

    # X-axis formatting (dates)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d\n%a'))
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=1))  # Weekly markers
    ax.xaxis.set_minor_locator(mdates.DayLocator(interval=1))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=0, ha='center', fontsize=11)

    # Set x-axis limits
    ax.set_xlim(mdates.date2num(CURRENT_MONDAY) - 0.5, mdates.date2num(end_filter_date))

    # Add vertical line for "today" (current Monday)
    ax.axvline(x=mdates.date2num(CURRENT_MONDAY), color='purple', linestyle='--',
              linewidth=2, alpha=0.7, label='Current Week Start')

    # Labels only (no title - PDF already has page title)
    ax.set_xlabel('Date', fontsize=11, weight='bold')
    ax.set_ylabel('Production Line', fontsize=14, weight='bold')

    # Grid
    ax.grid(axis='x', alpha=0.3, linestyle='--', which='major')
    ax.grid(axis='x', alpha=0.15, linestyle=':', which='minor')
    ax.set_axisbelow(True)

    # Enhanced legend with fabric tiers and non-working days
    legend_elements = [
        mpatches.Patch(facecolor='#3498db', edgecolor='#2c3e50', linewidth=1,
                      label='In Production (Status ≥ 15)', alpha=0.9),
        mpatches.Patch(facecolor='#27ae60', edgecolor='#27ae60', linewidth=1,
                      label='Tier 1: Fabric IN STOCK (ready)', alpha=0.7),
        mpatches.Patch(facecolor='#f39c12', edgecolor='#f39c12', linewidth=1,
                      label='Tier 2: Fabric ON ORDER (delayed)', alpha=0.7),
        mpatches.Patch(facecolor='#e74c3c', edgecolor='#e74c3c', linewidth=1,
                      label='Tier 3: Fabric NOT ORDERED (blocked)', alpha=0.7),
        mpatches.Patch(facecolor='#808080', edgecolor='none',
                      label='Factory Closed', alpha=0.25),
        plt.Line2D([0], [0], color='purple', linewidth=2, linestyle='--',
                  label='Current Week Start')
    ]
    # Place legend above the chart (with professional spacing from chart top)
    ax.legend(handles=legend_elements, loc='upper center', bbox_to_anchor=(0.5, 1.20),
             fontsize=9, framealpha=0.95, edgecolor='black', ncol=2)

    # Add commentary sections below the chart
    # Calculate statistics for commentary
    lines_running_dry = []
    for floor in floor_names:
        days_until_dry = floor_dry_days.get(floor, 0)
        if days_until_dry < days_forward:
            lines_running_dry.append((floor, days_until_dry))

    # Count orders by fabric tier (from queued orders only, not in-production)
    queued_chart_data = chart_data[chart_data['Status'] < IN_PRODUCTION_STATUS]
    tier_counts = queued_chart_data['Fabric_Tier'].value_counts().to_dict()
    # Ensure all tiers are present
    for tier in [1, 2, 3]:
        if tier not in tier_counts:
            tier_counts[tier] = 0

    # Count lines running dry in next 7 days (for stats, not displayed on chart)
    critical_lines = [floor for floor, days in lines_running_dry if days <= 7]

    # Adjust layout to fit chart properly - move chart and legend up
    plt.tight_layout(rect=[0, 0, 1, 0.97])  # Leave only 3% space at top

    # Save chart at high DPI - NO bbox_inches='tight' to prevent cropping
    plt.savefig(output_path, dpi=300)
    plt.close()

    logger.info(f"Enhanced Gantt chart with commentary saved to {output_path}")

    # Return tier days for summary table
    return floor_tier_days
def generate_pdf_report(pipeline_df: pd.DataFrame, gantt_path: Path, output_path: Path, floor_tier_days: dict = None):
    """
    Generate 2-page PDF report for daily meetings.

    Page 1: Critical Orders Pipeline List
    Page 2: Production Gantt Chart

    Args:
        pipeline_df: Pipeline data with traffic lights
        gantt_path: Path to Gantt chart PNG
        output_path: Path to save PDF
    """
    logger.info("Generating daily delivery PDF report...")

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
    title = Paragraph(
        "Daily Delivery Report - Morning Meeting",
        title_style
    )
    content.append(title)
    content.append(Spacer(1, 0.2*inch))

    # Timestamp
    timestamp = Paragraph(
        f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')} | "
        f"<b>As of:</b> {CURRENT_DATE.strftime('%Y-%m-%d')}",
        styles['Normal']
    )
    content.append(timestamp)
    content.append(Spacer(1, 0.2*inch))

    # PAGE 1: Critical Orders Pipeline
    content.append(Paragraph("Critical Orders Pipeline (Late Deliveries & Missing POs)", heading_style))

    # Filter to critical orders: Late deliveries (red/amber) OR missing POs
    critical_df = pipeline_df[
        (pipeline_df['Traffic_Light'].isin(['🔴 Red', '🟡 Yellow'])) |  # Late deliveries
        (pipeline_df['PO_Missing'] == True)  # Missing POs
    ].copy()

    # Consolidate orders by Customer + Order Date + Delivery Date
    # Group split orders (different sizes/branding) that share the same ERP dates
    consolidation_key = ['Customer_Name', 'Order_Date', 'ERP_Delivery']

    consolidated_rows = []
    for key, group in critical_df.groupby(consolidation_key, dropna=False):
        if len(group) > 1:
            # Multiple order lines - consolidate
            consolidated = {
                'Order_Number': ', '.join(group['Order_Number'].astype(str).unique()),  # Show all order numbers
                'Customer_Name': group['Customer_Name'].iloc[0],
                'Style code': f"{len(group)} lines",  # Show count of consolidated lines
                'Qty_Ordered': group['Qty_Ordered'].sum(),  # Sum quantities
                'ERP_Delivery': group['ERP_Delivery'].iloc[0],
                'Estimated_Delivery': group['Estimated_Delivery'].max(),  # Latest delivery date
                'Deviation_days': group['Deviation_days'].min(),  # Worst deviation
                'PO_Missing': group['PO_Missing'].any(),  # Flag if ANY line missing PO
                'Traffic_Light': group['Traffic_Light'].iloc[0],  # Use first (they should be similar)
                'Status': group['Status'].min(),  # Lowest status (highest priority)
                'Order_Date': group['Order_Date'].iloc[0]
            }
            consolidated_rows.append(consolidated)
        else:
            # Single order line - keep as is
            row = group.iloc[0]
            consolidated_rows.append({
                'Order_Number': str(row['Order_Number']),
                'Customer_Name': row['Customer_Name'],
                'Style code': row['Style code'],
                'Qty_Ordered': row['Qty_Ordered'],
                'ERP_Delivery': row['ERP_Delivery'],
                'Estimated_Delivery': row['Estimated_Delivery'],
                'Deviation_days': row['Deviation_days'],
                'PO_Missing': row['PO_Missing'],
                'Traffic_Light': row['Traffic_Light'],
                'Status': row['Status'],
                'Order_Date': row['Order_Date']
            })

    critical_df = pd.DataFrame(consolidated_rows)

    # Sort by Traffic Light (primary), ERP Status (secondary), then Deviation (tertiary)
    # Groups all Reds together, then Ambers, then Greens
    traffic_light_order = {'🔴 Red': 0, '🟡 Yellow': 1, '🟢 Green': 2}
    critical_df['Traffic_Light_Priority'] = critical_df['Traffic_Light'].map(traffic_light_order)
    critical_df = critical_df.sort_values(['Traffic_Light_Priority', 'Status', 'Deviation_days'])

    # Prepare table data with wrapped headers
    header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontSize=7,
        textColor=colors.whitesmoke,
        alignment=TA_CENTER,
        leading=8
    )

    table_data = [[
        Paragraph('Order #', header_style),
        Paragraph('Customer', header_style),
        Paragraph('Style', header_style),
        Paragraph('Qty', header_style),
        Paragraph('ERP<br/>Due', header_style),
        Paragraph('Est.<br/>Delivery', header_style),
        Paragraph('Deviation', header_style),
        Paragraph('PO', header_style),
        Paragraph('ERP<br/>Status', header_style),
        Paragraph('Delivery<br/>Status', header_style)
    ]]

    # Track row indices for coloring status cells and PO cells
    row_colors = []
    po_status_rows = []  # Track PO status for coloring

    for idx, row in enumerate(critical_df.iterrows(), start=1):  # ALL critical orders
        _, row = row  # Unpack tuple

        # Determine delivery status color (traffic light)
        if '🔴' in row['Traffic_Light'] or 'Red' in row['Traffic_Light']:
            delivery_status_text = 'Red'
            row_colors.append((idx, 'red'))
        elif '🟡' in row['Traffic_Light'] or 'Yellow' in row['Traffic_Light']:
            delivery_status_text = 'Amber'
            row_colors.append((idx, 'amber'))
        else:
            delivery_status_text = 'Green'
            row_colors.append((idx, 'green'))

        # Track PO status for coloring
        if row['PO_Missing']:
            po_text = '✗'
            po_status_rows.append((idx, 'missing'))
        else:
            po_text = '✓'
            po_status_rows.append((idx, 'present'))

        # ERP Status (numeric value from system)
        erp_status = str(int(row['Status'])) if pd.notna(row['Status']) else 'N/A'

        # Create paragraph styles for wrappable cells
        cell_style_left = ParagraphStyle(
            'CellLeft',
            parent=styles['Normal'],
            fontSize=6,
            alignment=TA_LEFT,
            leading=7
        )
        cell_style_center = ParagraphStyle(
            'CellCenter',
            parent=styles['Normal'],
            fontSize=6,
            alignment=TA_CENTER,
            leading=7
        )

        table_data.append([
            Paragraph(str(row['Order_Number']), cell_style_left),  # Wrappable order numbers
            Paragraph(str(row['Customer_Name'])[:40], cell_style_left),  # Wrappable customer names
            Paragraph(str(row['Style code'])[:15], cell_style_center),  # Wrappable styles
            str(int(row['Qty_Ordered'])),
            row['ERP_Delivery'].strftime('%d/%m/%y') if pd.notna(row['ERP_Delivery']) else 'N/A',
            row['Estimated_Delivery'].strftime('%d/%m/%y') if pd.notna(row['Estimated_Delivery']) else 'N/A',
            f"{int(row['Deviation_days'])}d" if pd.notna(row['Deviation_days']) else 'N/A',
            po_text,  # ✗ or ✓
            erp_status,  # ERP Status number
            delivery_status_text  # Traffic light visual
        ])

    # Create table with adjusted column widths for consolidated order numbers
    # Order #: wider for multiple orders | Customer: reduced | Style: same | Qty: smaller
    # ERP Due, Est. Delivery, Deviation: tighter | PO: small | ERP Status, Delivery Status: medium
    table = Table(table_data, colWidths=[1.0*inch, 1.3*inch, 0.7*inch, 0.35*inch, 0.6*inch, 0.6*inch, 0.5*inch, 0.25*inch, 0.45*inch, 0.65*inch])

    # Base table style
    style_commands = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),  # Center-align all headers
        ('ALIGN', (3, 1), (-1, -1), 'CENTER'),  # Center-align from Qty onwards (non-Paragraph cells)
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 4),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (3, 1), (-1, -1), 'Helvetica'),  # Non-Paragraph cells
        ('FONTSIZE', (3, 1), (-1, -1), 6),  # Non-Paragraph cells
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),  # Top align for wrapped text
        ('LEFTPADDING', (0, 0), (-1, -1), 3),  # Reduce padding for more space
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
    ]

    # Add colored backgrounds for delivery status cells (column 9 - last column)
    for row_idx, color in row_colors:
        if color == 'red':
            style_commands.append(('BACKGROUND', (9, row_idx), (9, row_idx), colors.HexColor('#e74c3c')))
            style_commands.append(('TEXTCOLOR', (9, row_idx), (9, row_idx), colors.white))
        elif color == 'amber':
            style_commands.append(('BACKGROUND', (9, row_idx), (9, row_idx), colors.HexColor('#f39c12')))
            style_commands.append(('TEXTCOLOR', (9, row_idx), (9, row_idx), colors.white))
        else:  # green
            style_commands.append(('BACKGROUND', (9, row_idx), (9, row_idx), colors.HexColor('#2ecc71')))
            style_commands.append(('TEXTCOLOR', (9, row_idx), (9, row_idx), colors.white))

    # Add colored text for PO column (column 7)
    for row_idx, po_status in po_status_rows:
        if po_status == 'missing':
            # Red X for missing PO
            style_commands.append(('TEXTCOLOR', (7, row_idx), (7, row_idx), colors.HexColor('#e74c3c')))
            style_commands.append(('FONTNAME', (7, row_idx), (7, row_idx), 'Helvetica-Bold'))
            style_commands.append(('FONTSIZE', (7, row_idx), (7, row_idx), 10))
        else:
            # Green checkmark for PO present
            style_commands.append(('TEXTCOLOR', (7, row_idx), (7, row_idx), colors.HexColor('#2ecc71')))
            style_commands.append(('FONTNAME', (7, row_idx), (7, row_idx), 'Helvetica-Bold'))
            style_commands.append(('FONTSIZE', (7, row_idx), (7, row_idx), 10))

    table.setStyle(TableStyle(style_commands))

    content.append(table)
    content.append(Spacer(1, 0.2*inch))

    # Legend
    legend_text = Paragraph(
        "<b>ERP Status:</b> Order progress in ERP system (lower numbers = earlier stage, higher priority)<br/>"
        "<b>Delivery Status:</b> "
        "● Red = Late >10 days | "
        "● Amber = Late 5-10 days | "
        "● Green = On time or early<br/>"
        "<b>PO Column:</b> <font color='#2ecc71'>✓</font> = PO received | <font color='#e74c3c'>✗</font> = PO missing<br/>"
        "<b>Dates:</b> DD/MM/YY format (e.g., 12/05/25 = 12 May 2025) | "
        "<b>Deviation:</b> Est. Delivery minus ERP Due (negative = delivering early)<br/>"
        "<b>Style Column:</b> Shows 'X lines' when orders are consolidated (same customer + dates)<br/>"
        "<b>Note:</b> Est. Delivery includes 12% buffer for pressing/packing",
        styles['Normal']
    )
    content.append(legend_text)
    content.append(Spacer(1, 0.2*inch))

    # Summary stats
    late_count = (critical_df['Traffic_Light'] == '🔴 Red').sum()
    missing_po_count = critical_df['PO_Missing'].sum()

    summary_text = Paragraph(
        f"<b>Summary:</b> {len(critical_df)} critical orders require attention | "
        f"{late_count} late deliveries | "
        f"{missing_po_count} missing POs",
        styles['Normal']
    )
    content.append(summary_text)

    # PAGE 2: Capacity Dashboard
    content.append(PageBreak())
    content.append(Paragraph("Production Capacity Dashboard - Next 60 Days", heading_style))

    # Add capacity dashboard image - 80% size with padding
    if gantt_path.exists():
        # 80% of previous size (8 x 5.6 inches) with natural padding
        dashboard_img = Image(str(gantt_path), width=8*inch, height=5.6*inch)
        content.append(dashboard_img)

    content.append(Spacer(1, 0.2*inch))

    # Dashboard interpretation
    interpretation = Paragraph(
        "<b>How to Read:</b> Each production line shows a 60-day timeline with four fabric status tiers: "
        "Blue (in production now), Green (fabric ready), Yellow (fabric on order), Red (fabric not ordered). "
        "Bar labels show production days for each tier. Y-axis shows line capacity, queued orders, and 'Dry in Xd' "
        "(when line runs out of work = blue + green days). Use 'Dry in Xd' to plan fabric procurement and new order intake.",
        styles['Normal']
    )
    content.append(interpretation)

    # Add summary table showing working days per line and production/fabric status
    if floor_tier_days:
        content.append(Spacer(1, 0.3 * inch))

        # Table title
        table_title = Paragraph("<b>Working Days per Line and Production/Fabric Status</b>", styles['Heading2'])
        content.append(table_title)
        content.append(Spacer(1, 0.1 * inch))

        # Create table data with headers
        table_data = [
            ["Production Line", "In Production", "Fabric Ready", "Fabric On Order", "Fabric Not Ordered"]
        ]

        # Add data for each floor in display order
        for floor in ['L01', 'L05', 'L02', 'L03']:
            if floor in floor_tier_days:
                days = floor_tier_days[floor]
                table_data.append([
                    floor,
                    str(days['blue']),
                    str(days['green']),
                    str(days['yellow']),
                    str(days['red'])
                ])

        # Create table with column widths
        summary_table = Table(table_data, colWidths=[1.5*inch, 1.5*inch, 1.5*inch, 1.5*inch, 1.5*inch])

        # Apply styling with color-coded headers
        summary_table.setStyle(TableStyle([
            # Header row styling with color-coded backgrounds
            ('BACKGROUND', (0, 0), (0, 0), colors.HexColor('#E0E0E0')),  # Gray for "Production Line"
            ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#3498db')),  # Blue for "In Production"
            ('BACKGROUND', (2, 0), (2, 0), colors.HexColor('#27ae60')),  # Green for "Fabric Ready"
            ('BACKGROUND', (3, 0), (3, 0), colors.HexColor('#f39c12')),  # Orange for "Fabric On Order"
            ('BACKGROUND', (4, 0), (4, 0), colors.HexColor('#e74c3c')),  # Red for "Fabric Not Ordered"
            ('TEXTCOLOR', (1, 0), (4, 0), colors.white),  # White text on colored headers
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),

            # Data rows styling
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f0f0')]),  # Alternating rows
        ]))

        content.append(summary_table)

    # Build PDF
    doc.build(content)
    logger.info(f"PDF report saved to {output_path}")


def export_csv(pipeline_df: pd.DataFrame):
    """
    Export critical pipeline list to CSV for daily meetings.
    Creates two CSVs:
    1. Consolidated view (matches PDF)
    2. Detailed view (all individual order lines)

    Args:
        pipeline_df: Pipeline data with traffic lights
    """
    # Select critical orders
    critical_df = pipeline_df[
        (pipeline_df['Traffic_Light'].isin(['🔴 Red', '🟡 Yellow'])) |
        (pipeline_df['Contact_Customer'] == True)
    ].copy()

    # Export detailed CSV (all individual lines)
    detailed_path = OUTPUT_DIR / "daily_pipeline_critical_orders_detailed.csv"
    export_cols = [
        'Order_Number', 'Order_Line', 'Customer_Name', 'Style code', 'Description',
        'Qty_Ordered', 'ERP_Delivery', 'Estimated_Delivery', 'Deviation_days',
        'PO_Missing', 'No_PO_Red_Flag', 'Late_Red_Flag', 'FIFO_Red_Flag',
        'Traffic_Light', 'Contact_Customer', 'Floor', 'Status', 'Order_Date'
    ]
    critical_df[export_cols].to_csv(detailed_path, index=False)
    logger.info(f"Detailed CSV exported to {detailed_path}")

    # Export consolidated CSV (matches PDF)
    consolidated_path = OUTPUT_DIR / "daily_pipeline_critical_orders_consolidated.csv"

    # Apply same consolidation logic as PDF
    consolidation_key = ['Customer_Name', 'Order_Date', 'ERP_Delivery']
    consolidated_rows = []

    for key, group in critical_df.groupby(consolidation_key, dropna=False):
        if len(group) > 1:
            # Multiple order lines - consolidate
            consolidated = {
                'Order_Numbers': ', '.join(group['Order_Number'].astype(str).unique()),
                'Line_Count': len(group),
                'Customer_Name': group['Customer_Name'].iloc[0],
                'Styles': f"{len(group)} lines",
                'Total_Qty': group['Qty_Ordered'].sum(),
                'ERP_Delivery': group['ERP_Delivery'].iloc[0],
                'Estimated_Delivery': group['Estimated_Delivery'].max(),
                'Worst_Deviation_days': group['Deviation_days'].min(),
                'Any_PO_Missing': group['PO_Missing'].any(),
                'Traffic_Light': group['Traffic_Light'].iloc[0],
                'ERP_Status': group['Status'].min(),
                'Order_Date': group['Order_Date'].iloc[0]
            }
            consolidated_rows.append(consolidated)
        else:
            # Single order line
            row = group.iloc[0]
            consolidated_rows.append({
                'Order_Numbers': str(row['Order_Number']),
                'Line_Count': 1,
                'Customer_Name': row['Customer_Name'],
                'Styles': row['Style code'],
                'Total_Qty': row['Qty_Ordered'],
                'ERP_Delivery': row['ERP_Delivery'],
                'Estimated_Delivery': row['Estimated_Delivery'],
                'Worst_Deviation_days': row['Deviation_days'],
                'Any_PO_Missing': row['PO_Missing'],
                'Traffic_Light': row['Traffic_Light'],
                'ERP_Status': row['Status'],
                'Order_Date': row['Order_Date']
            })

    consolidated_csv_df = pd.DataFrame(consolidated_rows)

    # Sort by ERP Status, Traffic Light, then Deviation (matching PDF)
    traffic_light_order = {'🔴 Red': 0, '🟡 Yellow': 1, '🟢 Green': 2}
    consolidated_csv_df['Traffic_Light_Priority'] = consolidated_csv_df['Traffic_Light'].map(traffic_light_order)
    consolidated_csv_df = consolidated_csv_df.sort_values(['ERP_Status', 'Traffic_Light_Priority', 'Worst_Deviation_days'])
    consolidated_csv_df = consolidated_csv_df.drop(columns=['Traffic_Light_Priority'])

    consolidated_csv_df.to_csv(consolidated_path, index=False)
    logger.info(f"Consolidated CSV exported to {consolidated_path}")


def main():
    """Main execution function."""
    global CURRENT_DATE, CURRENT_MONDAY

    try:
        logger.info("=" * 80)
        logger.info("Starting Phase 5: Daily Delivery Report")
        logger.info("=" * 80)

        # Set date constants based on SFTP data timestamp
        CURRENT_DATE = get_sftp_data_date()
        CURRENT_MONDAY = CURRENT_DATE - timedelta(days=CURRENT_DATE.weekday())
        logger.info(f"Using SFTP data date: {CURRENT_DATE.strftime('%Y-%m-%d')}")
        logger.info(f"Week starting Monday: {CURRENT_MONDAY.strftime('%Y-%m-%d')}")

        # Ensure production schedule exists (run Phase 2 if needed)
        ensure_production_schedule_exists()

        # Load data
        schedule_df = load_production_schedule()
        orders_df = load_orders_data()
        debtors_df = load_debtors_data()

        # Calculate pipeline
        pipeline_df = calculate_pipeline_data(schedule_df, orders_df, debtors_df)

        # Generate capacity dashboard
        dashboard_path = OUTPUT_DIR / "production_capacity_dashboard.png"
        floor_tier_days = create_enhanced_gantt_chart(schedule_df, dashboard_path, days_forward=60)

        # Export CSV
        export_csv(pipeline_df)

        # Generate PDF report
        reports_dir = OUTPUT_DIR / "reports"
        reports_dir.mkdir(exist_ok=True)
        pdf_path = reports_dir / "daily_delivery_report.pdf"
        generate_pdf_report(pipeline_df, dashboard_path, pdf_path, floor_tier_days)

        logger.info("=" * 80)
        logger.info("Daily Delivery Report Complete!")
        logger.info(f"  PDF: {pdf_path}")
        logger.info(f"  CSV: {OUTPUT_DIR / 'daily_pipeline_critical_orders.csv'}")
        logger.info(f"  Capacity Dashboard: {dashboard_path}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error in daily delivery report: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
