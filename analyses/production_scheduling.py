#!/usr/bin/env python3
"""
Production Scheduling Analysis
Time Clothing Business Analysis System

Phase 2 of Time Clothing Business Analysis System
"""

import pandas as pd
import numpy as np
import math
import json
from pathlib import Path
from datetime import datetime, timedelta
import logging
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ORDERS_CSV = PROJECT_ROOT / "csvs/operations/current/orders.csv"
CUTSHEET_CSV = PROJECT_ROOT / "csvs/operations/current/cutsheet.csv"
FLOOR_CSV = PROJECT_ROOT / "csvs/reference/lookup_tables/table-floor.csv"
WORKDAYS_CSV = PROJECT_ROOT / "csvs/reference/lookup_tables/table-workdays.csv"
STYLE_MASTER_CSV = PROJECT_ROOT / "csvs/reference/master_data/style_master_listing.csv"
RAW_MATERIALS_CSV = PROJECT_ROOT / "csvs/reference/master_data/raw_materials.csv"
PO_FABRICS_CSV = PROJECT_ROOT / "csvs/operations/current/po_fabrics.csv"
PO_HISTORY_CSV = PROJECT_ROOT / "csvs/operations/history/yearly_po_history.csv"
QUOTATIONS_CSV = PROJECT_ROOT / "csvs/operations/current/quotations.csv"
HOLIDAYS_JSON = PROJECT_ROOT / "config/holidays_and_closures.json"
OUTPUT_DIR = PROJECT_ROOT / "analyses/output"

# Business constants (will be set dynamically based on SFTP data timestamp)
CURRENT_DATE = None  # Set dynamically in main()
CURRENT_MONDAY = None  # Set dynamically in main()
IN_PRODUCTION_DURATION = 3  # Days for Status >= 15 orders
PRESSING_PACKING_BUFFER = 1.12  # 12% buffer for pressing, packing, and final QC


def get_sftp_data_date() -> datetime:
    """
    Get the date when SFTP data was last pulled by checking the modification time
    of the orders.csv file.

    Returns:
        datetime: Date when SFTP data was last synchronized
    """
    if not ORDERS_CSV.exists():
        logger.warning(f"Orders file not found: {ORDERS_CSV}, using current date")
        return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

    # Get file modification time
    mtime = ORDERS_CSV.stat().st_mtime
    sftp_date = datetime.fromtimestamp(mtime).replace(hour=0, minute=0, second=0, microsecond=0)

    logger.info(f"SFTP data last pulled: {sftp_date.strftime('%Y-%m-%d %H:%M')}")
    return sftp_date


def load_orders_data():
    """
    Load orders CSV file with proper encoding and column handling.

    Returns:
        pd.DataFrame: Orders data

    Raises:
        FileNotFoundError: If orders CSV file doesn't exist
    """
    if not ORDERS_CSV.exists():
        raise FileNotFoundError(f"Orders file not found: {ORDERS_CSV}")

    logger.info(f"Loading orders data from {ORDERS_CSV}")

    try:
        df = pd.read_csv(ORDERS_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed, trying latin-1")
        df = pd.read_csv(ORDERS_CSV, encoding='latin-1')

    logger.info(f"Loaded {len(df)} order records")
    return df


def load_floor_capacity_data():
    """
    Load floor capacity data from table-floor.csv.

    Returns:
        pd.DataFrame: Floor capacity data

    Raises:
        FileNotFoundError: If floor CSV file doesn't exist
    """
    if not FLOOR_CSV.exists():
        raise FileNotFoundError(f"Floor capacity file not found: {FLOOR_CSV}")

    logger.info(f"Loading floor capacity data from {FLOOR_CSV}")

    try:
        df = pd.read_csv(FLOOR_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        df = pd.read_csv(FLOOR_CSV, encoding='latin-1')

    logger.info(f"Loaded {len(df)} floor capacity records")
    return df


def load_working_days_calendar():
    """
    Load working days calendar from table-workdays.csv.

    Returns:
        set: Set of datetime.date objects representing working days

    Raises:
        FileNotFoundError: If workdays CSV file doesn't exist
    """
    if not WORKDAYS_CSV.exists():
        raise FileNotFoundError(f"Working days calendar not found: {WORKDAYS_CSV}")

    logger.info(f"Loading working days calendar from {WORKDAYS_CSV}")

    try:
        df = pd.read_csv(WORKDAYS_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        df = pd.read_csv(WORKDAYS_CSV, encoding='latin-1')

    # Parse dates (DD/MM/YY format)
    df['Date'] = pd.to_datetime(df['Date'], dayfirst=True, errors='coerce')

    # Filter to working days only (Working day? = 'Yes')
    working_days = df[df['Working day?'] == 'Yes']['Date'].dt.date
    working_days_set = set(working_days)

    logger.info(f"Loaded {len(working_days_set)} working days from calendar")
    logger.info(f"Date range: {min(working_days_set)} to {max(working_days_set)}")

    # Apply manual factory closures from JSON (overrides CSV)
    working_days_set = apply_factory_closures(working_days_set)

    return working_days_set


def load_factory_closures():
    """
    Load factory closures from config/holidays_and_closures.json.

    Returns:
        list: List of closure dictionaries with start_date, end_date, name, etc.
    """
    if not HOLIDAYS_JSON.exists():
        logger.info(f"No factory closures JSON found at {HOLIDAYS_JSON}")
        return []

    try:
        with open(HOLIDAYS_JSON, 'r') as f:
            data = json.load(f)
            closures = data.get('factory_closures', [])
            logger.info(f"Loaded {len(closures)} factory closures from JSON")
            return closures
    except Exception as e:
        logger.warning(f"Error loading factory closures JSON: {e}")
        return []


def apply_factory_closures(working_days_set):
    """
    Remove factory closure dates from the working days set.

    This function overrides table-workdays.csv with manual closures defined in JSON.

    Args:
        working_days_set (set): Set of datetime.date objects

    Returns:
        set: Updated working days set with closures removed
    """
    closures = load_factory_closures()

    if not closures:
        return working_days_set

    removed_count = 0
    for closure in closures:
        try:
            start = datetime.strptime(closure['start_date'], '%Y-%m-%d').date()
            end = datetime.strptime(closure['end_date'], '%Y-%m-%d').date()
            closure_name = closure.get('name', 'Unnamed closure')

            # Remove all dates in the closure period
            current = start
            while current <= end:
                if current in working_days_set:
                    working_days_set.discard(current)
                    removed_count += 1
                current += timedelta(days=1)

            logger.info(f"Applied closure: {closure_name} ({start} to {end}) - removed {removed_count} days")
        except Exception as e:
            logger.warning(f"Error applying closure {closure.get('name', 'unknown')}: {e}")

    return working_days_set


def load_cutsheet_data():
    """
    Load cutsheet CSV file with proper encoding.

    Returns:
        pd.DataFrame: Cutsheet data with cut numbers and quantities

    Raises:
        FileNotFoundError: If cutsheet CSV file doesn't exist
    """
    if not CUTSHEET_CSV.exists():
        raise FileNotFoundError(f"Cutsheet file not found: {CUTSHEET_CSV}")

    logger.info(f"Loading cutsheet data from {CUTSHEET_CSV}")

    try:
        df = pd.read_csv(CUTSHEET_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed, trying latin-1")
        df = pd.read_csv(CUTSHEET_CSV, encoding='latin-1')

    logger.info(f"Loaded {len(df)} cutsheet records")
    return df


def load_fabric_data():
    """
    Load fabric-related data from 4 CSVs and return as separate DataFrames.

    This function loads:
    1. Style master (style → main fabric code mapping)
    2. Raw materials inventory (current stock levels)
    3. PO fabrics (purchase orders for fabric)
    4. PO history (GRN receipts)

    Returns:
        tuple: (style_fabrics_df, fabric_inventory_df, po_fabrics_df, grn_history_df)

    Raises:
        FileNotFoundError: If any required CSV file doesn't exist
    """
    # 1. Load style master listing
    if not STYLE_MASTER_CSV.exists():
        raise FileNotFoundError(f"Style master file not found: {STYLE_MASTER_CSV}")

    logger.info(f"Loading style master from {STYLE_MASTER_CSV}")
    try:
        style_df = pd.read_csv(STYLE_MASTER_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed for style master, trying latin-1")
        style_df = pd.read_csv(STYLE_MASTER_CSV, encoding='latin-1')

    # Extract relevant columns (Note: style master doesn't have "Product group")
    style_fabrics = style_df[[
        'Style', 'Main fabric code', 'Main fabric description', 'Group'
    ]].copy()
    logger.info(f"Loaded {len(style_fabrics)} style records")

    # 2. Load raw materials (fabric inventory)
    if not RAW_MATERIALS_CSV.exists():
        raise FileNotFoundError(f"Raw materials file not found: {RAW_MATERIALS_CSV}")

    logger.info(f"Loading raw materials from {RAW_MATERIALS_CSV}")
    try:
        materials_df = pd.read_csv(RAW_MATERIALS_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed for raw materials, trying latin-1")
        materials_df = pd.read_csv(RAW_MATERIALS_CSV, encoding='latin-1')

    # Filter to fabrics only (Type = 'F') and extract relevant columns
    fabric_inventory = materials_df[materials_df['Type'] == 'F'][[
        'Stock code', 'Full stock code', 'Description', 'Balance on Hand'
    ]].copy()
    logger.info(f"Loaded {len(fabric_inventory)} fabric inventory records")

    # 3. Load PO fabrics (purchase orders)
    if not PO_FABRICS_CSV.exists():
        raise FileNotFoundError(f"PO fabrics file not found: {PO_FABRICS_CSV}")

    logger.info(f"Loading PO fabrics from {PO_FABRICS_CSV}")
    try:
        po_df = pd.read_csv(PO_FABRICS_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed for PO fabrics, trying latin-1")
        po_df = pd.read_csv(PO_FABRICS_CSV, encoding='latin-1')

    # Parse dates (DD/MM/YYYY format)
    po_df['Date of order'] = pd.to_datetime(po_df['Date of order'], dayfirst=True, errors='coerce')
    po_df['Estimated arrival date'] = pd.to_datetime(po_df['Estimated arrival date'], dayfirst=True, errors='coerce')

    # Filter to Purchase Orders only
    po_fabrics = po_df[po_df['PO type'] == 'Purchase Order'][[
        'PO number', 'Raw material code', 'Description',
        'Date of order', 'Estimated arrival date',
        'Quantity ordered', 'Quantity received', 'Quantity outstanding', 'More expected'
    ]].copy()
    logger.info(f"Loaded {len(po_fabrics)} PO fabric records")

    # 4. Load PO history (GRN receipts)
    if not PO_HISTORY_CSV.exists():
        raise FileNotFoundError(f"PO history file not found: {PO_HISTORY_CSV}")

    logger.info(f"Loading PO history from {PO_HISTORY_CSV}")
    try:
        history_df = pd.read_csv(PO_HISTORY_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed for PO history, trying latin-1")
        history_df = pd.read_csv(PO_HISTORY_CSV, encoding='latin-1')

    # Parse dates (DD/MM/YYYY format)
    history_df['GRN date'] = pd.to_datetime(history_df['GRN date'], dayfirst=True, errors='coerce')

    # Extract GRN records
    grn_history = history_df[[
        'PO number', 'GRN reference', 'GRN date',
        'Raw material code', 'Description', 'Qty'
    ]].copy()
    logger.info(f"Loaded {len(grn_history)} GRN history records")

    return style_fabrics, fabric_inventory, po_fabrics, grn_history


def add_working_days(start_date, fractional_days, working_days_set):
    """
    Add a fractional number of working days to a start date, skipping non-working days.

    Args:
        start_date (datetime): Starting date
        fractional_days (float): Number of working days to add (can be fractional)
        working_days_set (set): Set of working days (datetime.date objects)

    Returns:
        datetime: End date after adding working days
    """
    if fractional_days <= 0:
        return start_date

    # Track cumulative working days
    cumulative_days = 0.0
    current_date = start_date

    # Iterate through calendar days until we accumulate enough working days
    while cumulative_days < fractional_days:
        # Check if current day is a working day
        if current_date.date() in working_days_set:
            # Add 1 working day
            cumulative_days += 1.0

            # If we've accumulated enough working days, we're done
            if cumulative_days >= fractional_days:
                # Handle fractional remainder (e.g., 0.3 days)
                # Just return current date (we don't go sub-day granular)
                return current_date

        # Move to next calendar day
        current_date += timedelta(days=1)

    return current_date


def calculate_fabric_requirement(order_row, cutsheet_df):
    """
    Calculate total fabric meters required for an order.

    Uses cutsheet data to determine quantity based on cut number.
    If cut number missing, falls back to order quantity with default fabric-per-garment ratio.

    Args:
        order_row (pd.Series): Order record from orders.csv
        cutsheet_df (pd.DataFrame): Cutsheet data

    Returns:
        float: Fabric meters required (default 1.5m per garment if unknown)
    """
    # Default fabric-per-garment conversion (meters)
    FABRIC_PER_GARMENT = 1.5

    # Try to get quantity from cutsheet first
    cut_number = order_row.get('Cut number', None)

    if pd.notna(cut_number) and cut_number != '':
        # Find matching cutsheet records
        matching_cuts = cutsheet_df[cutsheet_df['Cut number'] == cut_number]

        if len(matching_cuts) > 0:
            # Sum quantity across all sizes for this cut
            total_qty = matching_cuts['Quantity to Manufacture'].sum()
            fabric_required = total_qty * FABRIC_PER_GARMENT
            return fabric_required

    # Fallback: use order quantity
    order_qty = order_row.get('Qty ordered', 0)
    if pd.notna(order_qty) and order_qty > 0:
        fabric_required = order_qty * FABRIC_PER_GARMENT
        return fabric_required

    # Default: assume 1 garment
    return FABRIC_PER_GARMENT


def classify_fabric_tier(style_code, fabric_requirement, style_fabrics_df,
                        fabric_inventory_df, po_fabrics_df, grn_history_df):
    """
    Classify order into fabric availability tier (1, 2, or 3).

    Tier 1: Fabric in stock (Balance on Hand >= requirement)
    Tier 2: Fabric on order (PO outstanding qty + GRN receipts >= requirement)
    Tier 3: Fabric not ordered (no matching PO or insufficient qty)

    Client Decision: Use MAIN fabric only (po_fabrics.csv contains main fabrics)

    Args:
        style_code (str): Style code from order
        fabric_requirement (float): Meters needed
        style_fabrics_df (pd.DataFrame): Style → fabric code mapping
        fabric_inventory_df (pd.DataFrame): Current stock levels
        po_fabrics_df (pd.DataFrame): Purchase order fabrics
        grn_history_df (pd.DataFrame): GRN receipt history

    Returns:
        dict: {
            'tier': int (1, 2, or 3),
            'fabric_code': str,
            'in_stock': float,
            'on_order': float,
            'grn_received': float,
            'tentative': bool (True if Tier 3)
        }
    """
    # Default result (Tier 3 - conservative)
    result = {
        'tier': 3,
        'fabric_code': None,
        'in_stock': 0.0,
        'on_order': 0.0,
        'grn_received': 0.0,
        'tentative': True
    }

    # Step 1: Get fabric code from style master
    style_match = style_fabrics_df[style_fabrics_df['Style'] == style_code]

    if len(style_match) == 0:
        logger.warning(f"Style {style_code} not found in style master, defaulting to Tier 3")
        return result

    fabric_code = style_match.iloc[0]['Main fabric code']

    if pd.isna(fabric_code) or fabric_code == '':
        logger.warning(f"Style {style_code} has no main fabric code, defaulting to Tier 3")
        return result

    result['fabric_code'] = fabric_code

    # Step 2: Check stock (Tier 1 check)
    # Match fabric code (try both 'Stock code' and 'Full stock code')
    stock_match = fabric_inventory_df[
        (fabric_inventory_df['Stock code'].str.strip().str.upper() == str(fabric_code).strip().upper()) |
        (fabric_inventory_df['Full stock code'].str.strip().str.upper() == str(fabric_code).strip().upper())
    ]

    if len(stock_match) > 0:
        balance = stock_match.iloc[0]['Balance on Hand']
        result['in_stock'] = balance if pd.notna(balance) else 0.0

        # Tier 1: Sufficient stock
        if result['in_stock'] >= fabric_requirement:
            result['tier'] = 1
            result['tentative'] = False
            return result

    # Step 3: Check purchase orders (Tier 2 check)
    # Match by raw material code (may need to strip whitespace)
    po_match = po_fabrics_df[
        po_fabrics_df['Raw material code'].str.strip().str.upper() == str(fabric_code).strip().upper()
    ]

    if len(po_match) > 0:
        # Sum outstanding quantities across all POs
        outstanding = po_match['Quantity outstanding'].fillna(0).sum()
        result['on_order'] = outstanding

        # Check GRN receipts (partial deliveries)
        grn_match = grn_history_df[
            grn_history_df['Raw material code'].str.strip().str.upper() == str(fabric_code).strip().upper()
        ]

        if len(grn_match) > 0:
            grn_received = grn_match['Qty'].fillna(0).sum()
            result['grn_received'] = grn_received
        else:
            grn_received = 0.0

        # Total available = stock + outstanding + GRN received
        total_available = result['in_stock'] + result['on_order'] + result['grn_received']

        # Tier 2: Sufficient fabric on order OR "More expected" = "No" (order complete)
        if total_available >= fabric_requirement:
            result['tier'] = 2
            result['tentative'] = False
            return result

        # Check if more expected
        more_expected_no = (po_match['More expected'].str.upper() == 'NO').any()
        if more_expected_no and total_available > 0:
            # Fabric delivery complete, but might not be enough
            # Still classify as Tier 2 (order placed)
            result['tier'] = 2
            result['tentative'] = True  # Flag as tentative (insufficient qty)
            return result

    # Step 4: Default to Tier 3 (no fabric ordered or insufficient)
    result['tier'] = 3
    result['tentative'] = True
    return result


def prepare_orders_for_scheduling(orders_df, capacity_df):
    """
    Filter and prepare orders for production scheduling.

    Business Rules:
    - Exclude orders with Status = 20 (finished)
    - Exclude orders with Order complete = 'Y'
    - Merge with floor capacity data

    Args:
        orders_df (pd.DataFrame): Raw orders data
        capacity_df (pd.DataFrame): Floor capacity data

    Returns:
        pd.DataFrame: Prepared orders ready for scheduling
    """
    logger.info("Preparing orders for scheduling...")

    # Load fabric-related data for tier classification
    logger.info("Loading fabric data for tier classification...")
    try:
        style_fabrics_df, fabric_inventory_df, po_fabrics_df, grn_history_df = load_fabric_data()
        cutsheet_df = load_cutsheet_data()
        fabric_data_available = True
    except FileNotFoundError as e:
        logger.warning(f"Fabric data not available: {e}")
        logger.warning("All orders will be classified as Tier 3 (UNKNOWN)")
        fabric_data_available = False

    # Extract relevant columns
    # Based on CSV structure: Order date (col 2), Qty ordered (col 12), Order complete (col 14),
    # Selling price (col 15), Floor (col 20), Status (col 22)
    # Also include Style code, Cut number, Product group for fabric tier classification
    orders_clean = orders_df[[
        'Order number', 'Order line', 'Order date', 'Qty ordered',
        'Order complete', 'Selling price', 'Floor', 'Description', 'Status',
        'Style code', 'Cut number', 'Product group'
    ]].copy()

    # Rename Floor Description column to avoid confusion
    orders_clean = orders_clean.rename(columns={'Description': 'Floor_Description'})

    # Convert data types
    orders_clean['Order date'] = pd.to_datetime(orders_clean['Order date'], format='%d/%m/%Y', errors='coerce')
    orders_clean['Qty ordered'] = pd.to_numeric(orders_clean['Qty ordered'], errors='coerce')
    orders_clean['Selling price'] = pd.to_numeric(orders_clean['Selling price'], errors='coerce')
    orders_clean['Status'] = pd.to_numeric(orders_clean['Status'], errors='coerce')

    # Filter out completed and finished orders
    initial_count = len(orders_clean)
    orders_active = orders_clean[
        (orders_clean['Order complete'] != 'Y') &
        (orders_clean['Status'] != 20)
    ].copy()

    logger.info(f"Filtered from {initial_count} to {len(orders_active)} active orders")

    # NEW: Filter out buyout items (client decision - exclude from production scheduling)
    # Buyout items: caps, boots, shoes, gloves, bags, PPE (not manufactured in-house)
    if fabric_data_available:
        # Merge with style master to get Group field
        orders_with_style = orders_active.merge(
            style_fabrics_df[['Style', 'Group']],
            left_on='Style code',
            right_on='Style',
            how='left'
        )

        # Filter out buyout items (Group contains 'BUY' OR Product group from orders.csv = 'BUY')
        pre_buyout_count = len(orders_with_style)
        orders_active = orders_with_style[
            (~orders_with_style['Group'].fillna('').str.contains('BUY', case=False, na=False)) &
            (orders_with_style['Product group'].fillna('') != 'BUY')  # From orders.csv
        ].copy()

        buyout_filtered = pre_buyout_count - len(orders_active)
        if buyout_filtered > 0:
            logger.info(f"Excluded {buyout_filtered} buyout items from scheduling")

    # NEW: Normalize Status field (0 and blank are equivalent - client decision)
    orders_active['Status'] = orders_active['Status'].replace(0, np.nan)
    orders_active['Status'] = orders_active['Status'].fillna(0)

    # Prepare capacity data
    capacity_clean = capacity_df[['Floor code', 'Expected production per day']].copy()
    capacity_clean = capacity_clean.rename(columns={
        'Floor code': 'Floor',
        'Expected production per day': 'Daily_Capacity'
    })
    capacity_clean['Daily_Capacity'] = pd.to_numeric(capacity_clean['Daily_Capacity'], errors='coerce')

    # Merge with capacity data
    orders_with_capacity = orders_active.merge(
        capacity_clean,
        on='Floor',
        how='left'
    )

    # Check for missing or zero capacity data
    missing_capacity = orders_with_capacity[
        (orders_with_capacity['Daily_Capacity'].isna()) |
        (orders_with_capacity['Daily_Capacity'] == 0)
    ]
    if len(missing_capacity) > 0:
        logger.warning(f"{len(missing_capacity)} orders have no/zero matching floor capacity")
        # Remove orders with no capacity data
        orders_with_capacity = orders_with_capacity[
            (orders_with_capacity['Daily_Capacity'].notna()) &
            (orders_with_capacity['Daily_Capacity'] > 0)
        ].copy()

    # Calculate production days required (handle edge cases)
    def calc_production_days(row):
        qty = row['Qty ordered']
        capacity = row['Daily_Capacity']

        # Handle edge cases
        if pd.isna(qty) or pd.isna(capacity) or capacity == 0:
            return 1  # Default to 1 day
        if qty <= 0:
            return 1  # Minimum 1 day

        return math.ceil(qty / capacity)

    def calc_fractional_duration(row):
        """
        Calculate exact fractional production time with pressing/packing buffer.

        Includes 12% buffer for post-production processes (pressing, packing, QC).
        """
        qty = row['Qty ordered']
        capacity = row['Daily_Capacity']

        # Handle edge cases - return fractional equivalent of 1 day + buffer
        if pd.isna(qty) or pd.isna(capacity) or capacity == 0:
            return 1.0 * PRESSING_PACKING_BUFFER
        if qty <= 0:
            return 1.0 * PRESSING_PACKING_BUFFER

        # Calculate production time with 12% pressing/packing buffer
        return (qty / capacity) * PRESSING_PACKING_BUFFER

    # Calculate both rounded (for display) and fractional (for scheduling)
    orders_with_capacity['Production_Days'] = orders_with_capacity.apply(
        calc_production_days,
        axis=1
    )
    orders_with_capacity['Fractional_Duration'] = orders_with_capacity.apply(
        calc_fractional_duration,
        axis=1
    )

    # Create composite order ID
    orders_with_capacity['Order_ID'] = (
        orders_with_capacity['Order number'].astype(str) + '-' +
        orders_with_capacity['Order line'].astype(str)
    )

    # NEW: Classify fabric tier for each order
    if fabric_data_available:
        logger.info("Classifying fabric tiers for all orders...")
        fabric_classifications = []

        for idx, order in orders_with_capacity.iterrows():
            # Calculate fabric requirement
            fabric_req = calculate_fabric_requirement(order, cutsheet_df)

            # Classify tier
            fabric_info = classify_fabric_tier(
                style_code=order['Style code'],
                fabric_requirement=fabric_req,
                style_fabrics_df=style_fabrics_df,
                fabric_inventory_df=fabric_inventory_df,
                po_fabrics_df=po_fabrics_df,
                grn_history_df=grn_history_df
            )

            fabric_classifications.append({
                'Order_ID': order['Order_ID'],
                'Fabric_Tier': fabric_info['tier'],
                'Fabric_Code': fabric_info['fabric_code'],
                'Fabric_In_Stock': fabric_info['in_stock'],
                'Fabric_On_Order': fabric_info['on_order'],
                'Fabric_GRN_Received': fabric_info['grn_received'],
                'Tentative': fabric_info['tentative'],
                'Fabric_Requirement': fabric_req
            })

        # Merge fabric tier back into orders
        fabric_df = pd.DataFrame(fabric_classifications)
        orders_with_capacity = orders_with_capacity.merge(fabric_df, on='Order_ID', how='left')

        # Log tier distribution
        tier_counts = orders_with_capacity['Fabric_Tier'].value_counts().sort_index()
        logger.info(f"Fabric tier distribution:")
        for tier, count in tier_counts.items():
            tier_name = {1: 'IN_STOCK', 2: 'ON_ORDER', 3: 'NOT_ORDERED'}.get(tier, 'UNKNOWN')
            logger.info(f"  Tier {tier} ({tier_name}): {count} orders")

    else:
        # No fabric data available - default all to Tier 3
        orders_with_capacity['Fabric_Tier'] = 3
        orders_with_capacity['Fabric_Code'] = None
        orders_with_capacity['Fabric_In_Stock'] = 0.0
        orders_with_capacity['Fabric_On_Order'] = 0.0
        orders_with_capacity['Fabric_GRN_Received'] = 0.0
        orders_with_capacity['Tentative'] = True
        orders_with_capacity['Fabric_Requirement'] = 0.0

    # Default missing tiers to Tier 3 (conservative)
    orders_with_capacity['Fabric_Tier'] = orders_with_capacity['Fabric_Tier'].fillna(3)
    orders_with_capacity['Tentative'] = orders_with_capacity['Tentative'].fillna(True)

    logger.info(f"Prepared {len(orders_with_capacity)} orders for scheduling (with fabric tier classification)")

    return orders_with_capacity


def calculate_production_schedule(orders_df, current_monday, working_days_set):
    """
    Calculate start and end dates for each order using FIFO logic with working days calendar.

    Business Rules:
    1. Status >= 15: Already in production, 3-day completion from current Monday
    2. Status < 15: FIFO queue, sorted by Status (asc) then Order date (asc)
    3. Each order blocks the production line until complete
    4. Only working days count (weekends and holidays excluded)

    Args:
        orders_df (pd.DataFrame): Prepared orders with capacity data
        current_monday (datetime): Reference date for calculations
        working_days_set (set): Set of working days (datetime.date objects)

    Returns:
        pd.DataFrame: Schedule with start/end dates for each order
    """
    logger.info("Calculating production schedule with FIFO logic (using working days calendar)...")

    # NEW SORTING LOGIC: Fabric tier first, then Status (DESCENDING), then date
    # Fabric_Tier (ascending): Tier 1 (in stock) → Tier 2 (on order) → Tier 3 (not ordered)
    # Status (DESCENDING): Higher status (15, 14...) before lower status (5, 4..., 0)
    #   - Prioritizes in-production orders over queued orders within same tier
    # Order date (ascending): FIFO - oldest orders first
    # Order_ID (ascending): Tie-breaker for consistency
    orders_sorted = orders_df.sort_values(
        ['Fabric_Tier', 'Status', 'Order date', 'Order_ID'],
        ascending=[True, False, True, True]  # KEY CHANGE: Status now DESCENDING!
    ).copy()

    # Track when each production line becomes available (using fractional time)
    line_end_dates = {}  # Maps floor -> cumulative fractional days from current_monday

    schedule_records = []

    for idx, order in orders_sorted.iterrows():
        floor = order['Floor']
        status = order['Status']
        production_days = order['Production_Days']  # Integer (for display)
        fractional_duration = order['Fractional_Duration']  # Float (for scheduling)

        if status >= 15:
            # Already in production - fixed 3-day rule (using working days)
            start_date = current_monday
            end_date = add_working_days(start_date, IN_PRODUCTION_DURATION, working_days_set)
            queue_position = 0  # In production, not in queue
        else:
            # FIFO queue logic (using fractional time + working days)
            # Initialize line if not seen before
            if floor not in line_end_dates:
                line_end_dates[floor] = current_monday  # Start at current Monday

            # Order starts when line becomes free
            start_date = line_end_dates[floor]

            # Add working days (fractional duration)
            end_date = add_working_days(start_date, fractional_duration, working_days_set)

            # Update line availability (next order starts when this one ends)
            line_end_dates[floor] = end_date

            # Calculate queue position (how many FIFO orders on this line before this one)
            queue_position = len([
                r for r in schedule_records
                if r['Floor'] == floor and r['Status'] < 15
            ]) + 1

        schedule_records.append({
            'Order_ID': order['Order_ID'],
            'Order_Number': order['Order number'],
            'Order_Line': order['Order line'],
            'Order_Date': order['Order date'],
            'Floor': floor,
            'Floor_Description': order['Floor_Description'],
            'Status': status,
            'Qty_Ordered': order['Qty ordered'],
            'Daily_Capacity': order['Daily_Capacity'],
            'Production_Days': production_days,  # Integer for display
            'Fractional_Duration': fractional_duration,  # Float for accurate tracking
            'Start_Date': start_date,
            'End_Date': end_date,
            'Queue_Position': queue_position,
            'Selling_Price': order['Selling price'],
            'Order_Value': order['Qty ordered'] * order['Selling price'],
            # NEW: Fabric tier columns
            'Fabric_Tier': order.get('Fabric_Tier', 3),
            'Fabric_Code': order.get('Fabric_Code', None),
            'Fabric_In_Stock': order.get('Fabric_In_Stock', 0.0),
            'Fabric_On_Order': order.get('Fabric_On_Order', 0.0),
            'Fabric_GRN_Received': order.get('Fabric_GRN_Received', 0.0),
            'Tentative': order.get('Tentative', True),
            'Fabric_Requirement': order.get('Fabric_Requirement', 0.0)
        })

    schedule_df = pd.DataFrame(schedule_records)

    logger.info(f"Calculated schedule for {len(schedule_df)} orders")

    # Log summary by status
    in_production = len(schedule_df[schedule_df['Status'] >= 15])
    in_queue = len(schedule_df[schedule_df['Status'] < 15])
    logger.info(f"  - In production (Status >= 15): {in_production}")
    logger.info(f"  - In FIFO queue (Status < 15): {in_queue}")

    return schedule_df


def calculate_line_utilization(schedule_df, analysis_period_days=60):
    """
    Calculate utilization metrics for each production line.

    Args:
        schedule_df (pd.DataFrame): Production schedule
        analysis_period_days (int): Number of days to analyze

    Returns:
        pd.DataFrame: Line utilization summary
    """
    logger.info("Calculating line utilization metrics...")

    utilization_records = []

    for floor in schedule_df['Floor'].unique():
        floor_orders = schedule_df[schedule_df['Floor'] == floor]

        # Total production days scheduled (use fractional for accuracy)
        total_busy_days = floor_orders['Fractional_Duration'].sum()

        # Number of orders
        num_orders = len(floor_orders)

        # In production vs queue
        in_production = len(floor_orders[floor_orders['Status'] >= 15])
        in_queue = len(floor_orders[floor_orders['Status'] < 15])

        # Latest end date
        latest_end = floor_orders['End_Date'].max()
        days_to_clear = (latest_end - CURRENT_MONDAY).days if pd.notna(latest_end) else 0

        # Utilization percentage (busy days / analysis period)
        utilization_pct = (total_busy_days / analysis_period_days * 100) if analysis_period_days > 0 else 0

        # Total order value
        total_value = floor_orders['Order_Value'].sum()

        # Average production days per order
        avg_production_days = floor_orders['Production_Days'].mean()

        # Get floor description and capacity
        floor_desc = floor_orders['Floor_Description'].iloc[0] if len(floor_orders) > 0 else floor
        daily_capacity = floor_orders['Daily_Capacity'].iloc[0] if len(floor_orders) > 0 else 0

        utilization_records.append({
            'Floor': floor,
            'Floor_Description': floor_desc,
            'Daily_Capacity': daily_capacity,
            'Total_Orders': num_orders,
            'In_Production': in_production,
            'In_Queue': in_queue,
            'Total_Busy_Days': total_busy_days,
            'Days_To_Clear_Queue': days_to_clear,
            'Utilization_Pct': utilization_pct,
            'Total_Order_Value': total_value,
            'Avg_Production_Days': avg_production_days
        })

    utilization_df = pd.DataFrame(utilization_records)

    # Sort by utilization percentage (highest first) - these are bottlenecks
    utilization_df = utilization_df.sort_values('Utilization_Pct', ascending=False)

    logger.info(f"Calculated utilization for {len(utilization_df)} production lines")

    return utilization_df


def save_report_to_csv(df, filename):
    """
    Save DataFrame to CSV file in output directory.

    Args:
        df (pd.DataFrame): Data to save
        filename (str): Output filename
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / filename
    df.to_csv(output_path, index=False)

    logger.info(f"Saved report to {output_path}")


def create_gantt_chart(schedule_df, days_to_show=30):
    """
    Create an enhanced Gantt chart showing production schedule by line.

    Features:
    - Color coding by status (in production vs queued)
    - Order quantities displayed on bars
    - Queue position numbers
    - Visual separation between current and queued work
    - Capacity information on y-axis

    Args:
        schedule_df (pd.DataFrame): Production schedule
        days_to_show (int): Number of days to display

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating enhanced Gantt chart...")

    # Filter to show only next N days
    end_filter_date = CURRENT_MONDAY + timedelta(days=days_to_show)
    chart_data = schedule_df[schedule_df['Start_Date'] < end_filter_date].copy()

    # Sort by utilization (most loaded first) for better visibility
    floor_order = chart_data.groupby('Floor')['Production_Days'].sum().sort_values(ascending=False).index.tolist()
    floor_to_y = {floor: idx for idx, floor in enumerate(floor_order)}

    # Create figure with more height for labels
    fig, ax = plt.subplots(figsize=(16, max(8, len(floor_order) * 0.8)))

    # Track drawn orders per line for spacing
    line_positions = {floor: [] for floor in floor_order}

    # Plot each order as a horizontal bar
    for idx, order in chart_data.iterrows():
        floor = order['Floor']
        y_pos = floor_to_y[floor]

        start = order['Start_Date']
        end = order['End_Date']
        duration = order['Production_Days']
        status = order['Status']
        qty = order['Qty_Ordered']  # Note: underscore in schedule_df
        queue_pos = order['Queue_Position']

        # Color and styling by status
        if status >= 15:
            color = '#3498db'  # Blue - in production (solid)
            alpha = 0.9
            edge_width = 2
            edge_color = '#2c3e50'
            bar_height = 0.7
        else:
            color = '#f39c12'  # Orange - queued (lighter)
            alpha = 0.7
            edge_width = 1
            edge_color = '#d68910'
            bar_height = 0.6

        # Calculate bar position
        start_num = mdates.date2num(start)
        end_num = mdates.date2num(end)
        width = end_num - start_num

        # Draw bar
        bar = ax.barh(y_pos, width, left=start_num,
                     height=bar_height, color=color, alpha=alpha,
                     edgecolor=edge_color, linewidth=edge_width)

        # Add order information on bar (if wide enough)
        if duration >= 1.5:  # Show info if bar is wide enough
            mid_point = start_num + width/2

            # Order ID and quantity
            label = f"{order['Order_ID'][:12]}\n{int(qty)} units"
            ax.text(mid_point, y_pos, label,
                   ha='center', va='center', fontsize=7,
                   color='white' if status >= 15 else '#2c3e50',
                   weight='bold')

        # Add queue position marker for queued orders
        if status < 15 and queue_pos <= 5:  # Show position for first 5 in queue
            ax.text(start_num - 0.3, y_pos, f"#{int(queue_pos)}",
                   ha='right', va='center', fontsize=8,
                   weight='bold', color='#e74c3c',
                   bbox=dict(boxstyle='circle,pad=0.3', facecolor='white',
                            edgecolor='#e74c3c', linewidth=1.5))

    # Configure Y-axis with line info
    y_labels = []
    for floor in floor_order:
        floor_data = chart_data[chart_data['Floor'] == floor].iloc[0]
        desc = floor_data['Floor_Description'][:25]
        capacity = floor_data['Daily_Capacity']

        # Count in-production vs queued
        floor_orders = chart_data[chart_data['Floor'] == floor]
        in_prod = len(floor_orders[floor_orders['Status'] >= 15])
        queued = len(floor_orders[floor_orders['Status'] < 15])

        label = f"{floor}\n{desc}\n({capacity:.0f}/day | {in_prod} active, {queued} queued)"
        y_labels.append(label)

    ax.set_yticks(range(len(floor_order)))
    ax.set_yticklabels(y_labels, fontsize=8)
    ax.set_ylim(-0.5, len(floor_order) - 0.5)

    # X-axis formatting (dates)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d\n%a'))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    ax.xaxis.set_minor_locator(mdates.DayLocator(interval=1))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=0, ha='center', fontsize=9)

    # Set x-axis limits
    ax.set_xlim(mdates.date2num(CURRENT_MONDAY) - 0.5, mdates.date2num(end_filter_date))

    # Add vertical line for "today" (current Monday)
    ax.axvline(x=mdates.date2num(CURRENT_MONDAY), color='red', linestyle='--',
              linewidth=2, alpha=0.7, label='Current Week Start')

    # Labels and title
    ax.set_xlabel('Date', fontsize=12, weight='bold')
    ax.set_ylabel('Production Line', fontsize=12, weight='bold')
    ax.set_title(f'Production Schedule - Next {days_to_show} Days\n'
                f'From {CURRENT_MONDAY.strftime("%Y-%m-%d")} | Orders sized by duration, labeled with quantities',
                fontsize=14, weight='bold', pad=20)

    # Grid
    ax.grid(axis='x', alpha=0.3, linestyle='--', which='major')
    ax.grid(axis='x', alpha=0.15, linestyle=':', which='minor')
    ax.set_axisbelow(True)

    # Enhanced legend
    legend_elements = [
        mpatches.Patch(facecolor='#3498db', edgecolor='#2c3e50', linewidth=2,
                      label='In Production (Status ≥ 15) - 3 day rule', alpha=0.9),
        mpatches.Patch(facecolor='#f39c12', edgecolor='#d68910', linewidth=1,
                      label='Queued (Status < 15) - FIFO order', alpha=0.7),
        plt.Line2D([0], [0], color='red', linewidth=2, linestyle='--',
                  label='Current Week Start')
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=9,
             framealpha=0.95, edgecolor='black')

    # Tight layout
    plt.tight_layout()

    # Save chart
    chart_path = OUTPUT_DIR / 'production_gantt_chart.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved enhanced Gantt chart to {chart_path}")

    return str(chart_path)


def create_backlog_overflow_timeline(schedule_df, utilization_df, analysis_period_days=60):
    """
    Create a backlog overflow timeline showing how far into the future work extends.

    This visualization shows the scale of the backlog problem by displaying:
    - Current analysis period (60 days) as solid bar
    - Overflow backlog extending months/years into future as hatched bar
    - Completion dates and order counts

    Args:
        schedule_df (pd.DataFrame): Production schedule
        utilization_df (pd.DataFrame): Line utilization summary
        analysis_period_days (int): Analysis period in days (default 60)

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating backlog overflow timeline...")

    # Sort lines by utilization (worst first)
    util_sorted = utilization_df.sort_values('Utilization_Pct', ascending=False).copy()

    # Create figure
    fig, ax = plt.subplots(figsize=(14, max(8, len(util_sorted) * 1.2)))

    # Y-axis positions
    y_positions = {row['Floor']: i for i, (idx, row) in enumerate(util_sorted.iterrows())}

    # Draw bars for each line
    for idx, line in util_sorted.iterrows():
        floor = line['Floor']
        y_pos = y_positions[floor]

        total_days = line['Total_Busy_Days']
        days_in_period = min(total_days, analysis_period_days)
        overflow_days = max(0, total_days - analysis_period_days)

        # Get order counts
        floor_orders = schedule_df[schedule_df['Floor'] == floor]
        in_production = len(floor_orders[floor_orders['Status'] >= 15])
        queued = len(floor_orders[floor_orders['Status'] < 15])

        # Calculate orders in current period vs overflow
        period_end = CURRENT_MONDAY + timedelta(days=analysis_period_days)
        orders_in_period = len(floor_orders[floor_orders['Start_Date'] < period_end])
        orders_overflow = len(floor_orders) - orders_in_period

        # Determine color based on severity
        util_pct = line['Utilization_Pct']
        if util_pct >= 500:
            color = '#c0392b'  # Dark red - extreme
        elif util_pct >= 300:
            color = '#e74c3c'  # Red - critical
        elif util_pct >= 100:
            color = '#f39c12'  # Orange - overloaded
        else:
            color = '#2ecc71'  # Green - manageable

        # Draw current period bar (solid)
        current_bar = ax.barh(y_pos, days_in_period, left=0, height=0.6,
                             color=color, alpha=0.9, edgecolor='#2c3e50', linewidth=2)

        # Draw overflow bar (hatched)
        if overflow_days > 0:
            overflow_bar = ax.barh(y_pos, overflow_days, left=days_in_period, height=0.6,
                                   color=color, alpha=0.6, edgecolor='#2c3e50', linewidth=1,
                                   hatch='///')

        # Add text labels on bars
        # Current period label
        if days_in_period >= 10:
            ax.text(days_in_period / 2, y_pos,
                   f"{days_in_period:.0f} days\n{orders_in_period} orders",
                   ha='center', va='center', fontsize=8, weight='bold', color='white')

        # Overflow label
        if overflow_days > 0:
            overflow_months = int(overflow_days / 30)
            completion_date = CURRENT_MONDAY + timedelta(days=int(total_days))

            label_x = days_in_period + (overflow_days / 2)
            if overflow_days >= 30:
                ax.text(label_x, y_pos,
                       f"{overflow_days:.0f} days ({overflow_months} mo)\n{orders_overflow} orders",
                       ha='center', va='center', fontsize=8, weight='bold', color='#2c3e50')

            # Add completion date at end
            ax.text(days_in_period + overflow_days + 5, y_pos,
                   f"→ {completion_date.strftime('%b %Y')}",
                   ha='left', va='center', fontsize=9, weight='bold', color=color)

    # Configure Y-axis
    y_labels = []
    for _, line in util_sorted.iterrows():
        floor_desc = line['Floor_Description'][:30]
        capacity = line['Daily_Capacity']
        util_pct = line['Utilization_Pct']

        # Status indicator
        if util_pct >= 500:
            status = '⚠️⚠️ EXTREME'
        elif util_pct >= 300:
            status = '⚠️ CRITICAL'
        elif util_pct >= 100:
            status = '⚠️ OVERLOAD'
        else:
            status = '✓ OK'

        label = f"{line['Floor']} - {floor_desc}\n{capacity:.0f}/day | {util_pct:.0f}% | {status}"
        y_labels.append(label)

    ax.set_yticks(range(len(util_sorted)))
    ax.set_yticklabels(y_labels, fontsize=8)
    ax.set_ylim(-0.5, len(util_sorted) - 0.5)

    # Configure X-axis
    max_days = util_sorted['Total_Busy_Days'].max()
    ax.set_xlim(0, max_days + 50)
    ax.set_xlabel('Days', fontsize=12, weight='bold')
    ax.set_ylabel('Production Line', fontsize=12, weight='bold')

    # Add vertical line at analysis period boundary
    ax.axvline(x=analysis_period_days, color='red', linestyle='--', linewidth=2, alpha=0.7)
    ax.text(analysis_period_days, len(util_sorted) - 0.3,
           f'{analysis_period_days}-Day\nAnalysis Window',
           ha='center', va='bottom', fontsize=9, weight='bold', color='red',
           bbox=dict(boxstyle='round,pad=0.4', facecolor='white', edgecolor='red', linewidth=2))

    # Title
    avg_overflow_months = int((util_sorted['Total_Busy_Days'].mean() - analysis_period_days) / 30)
    ax.set_title(f'Production Backlog Overflow Timeline\n'
                f'Current Period: {CURRENT_MONDAY.strftime("%b %d")} - {(CURRENT_MONDAY + timedelta(days=analysis_period_days)).strftime("%b %d, %Y")} | '
                f'Avg. Backlog: {avg_overflow_months} months',
                fontsize=14, weight='bold', pad=20)

    # Legend
    legend_elements = [
        mpatches.Patch(facecolor='#e74c3c', alpha=0.9, edgecolor='#2c3e50', linewidth=2,
                      label=f'Current {analysis_period_days}-day period (solid)'),
        mpatches.Patch(facecolor='#e74c3c', alpha=0.6, edgecolor='#2c3e50', linewidth=1,
                      hatch='///', label='Backlog overflow (hatched)'),
        plt.Line2D([0], [0], color='red', linewidth=2, linestyle='--',
                  label=f'{analysis_period_days}-day analysis window')
    ]
    ax.legend(handles=legend_elements, loc='lower right', fontsize=9,
             framealpha=0.95, edgecolor='black')

    # Grid
    ax.grid(axis='x', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    plt.tight_layout()

    # Save chart
    chart_path = OUTPUT_DIR / 'backlog_overflow_timeline.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved backlog overflow timeline to {chart_path}")

    return str(chart_path)


def create_utilization_chart(utilization_df):
    """
    Create a horizontal bar chart showing line utilization percentages.

    Args:
        utilization_df (pd.DataFrame): Line utilization data

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating utilization chart...")

    # Sort by utilization (highest first)
    util_sorted = utilization_df.sort_values('Utilization_Pct', ascending=True)

    # Create figure
    fig, ax = plt.subplots(figsize=(10, max(5, len(util_sorted) * 0.5)))

    # Color code by utilization level
    def get_util_color(pct):
        if pct >= 80:
            return '#e74c3c'  # Red - overloaded
        elif pct >= 60:
            return '#f39c12'  # Orange - busy
        else:
            return '#2ecc71'  # Green - manageable

    colors = [get_util_color(pct) for pct in util_sorted['Utilization_Pct']]

    # Plot horizontal bars
    bars = ax.barh(range(len(util_sorted)), util_sorted['Utilization_Pct'],
                   color=colors, alpha=0.8, edgecolor='black', linewidth=1)

    # Labels
    labels = [f"{row['Floor']}\n{row['Floor_Description']}"
             for _, row in util_sorted.iterrows()]
    ax.set_yticks(range(len(util_sorted)))
    ax.set_yticklabels(labels, fontsize=9)

    # Add value labels on bars
    for i, (bar, val) in enumerate(zip(bars, util_sorted['Utilization_Pct'])):
        width = bar.get_width()
        ax.text(width + 2, bar.get_y() + bar.get_height()/2,
               f'{val:.1f}%',
               ha='left', va='center', fontsize=9, weight='bold')

    # Reference line at 100%
    ax.axvline(x=100, color='red', linestyle='--', linewidth=2, alpha=0.5, label='100% Capacity')

    # Formatting
    ax.set_xlabel('Utilization %', fontsize=11, weight='bold')
    ax.set_ylabel('Production Line', fontsize=11, weight='bold')
    ax.set_title('Line Utilization - Next 60 Days', fontsize=14, weight='bold', pad=20)
    ax.set_xlim(0, max(util_sorted['Utilization_Pct'].max() * 1.15, 110))

    # Grid
    ax.grid(axis='x', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    # Legend
    legend_elements = [
        mpatches.Patch(color='#e74c3c', label='Overloaded (≥80%)'),
        mpatches.Patch(color='#f39c12', label='Busy (60-80%)'),
        mpatches.Patch(color='#2ecc71', label='Manageable (<60%)')
    ]
    ax.legend(handles=legend_elements, loc='lower right', fontsize=9)

    plt.tight_layout()

    # Save
    chart_path = OUTPUT_DIR / 'line_utilization.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved utilization chart to {chart_path}")

    return str(chart_path)


def create_capacity_utilization_dashboard(utilization_df, schedule_df, analysis_period_days=60):
    """
    Create a capacity utilization dashboard showing utilization bars and actionable insights.

    This addresses Option 3: Capacity Utilization Dashboard
    Shows utilization %, days booked/free, and recommended actions.

    Args:
        utilization_df (pd.DataFrame): Line utilization summary
        schedule_df (pd.DataFrame): Full production schedule
        analysis_period_days (int): Analysis period in days

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating capacity utilization dashboard...")

    # Sort by utilization descending (worst first)
    util_sorted = utilization_df.sort_values('Utilization_Pct', ascending=False).copy()

    # Create figure with larger size for readability
    fig, ax = plt.subplots(figsize=(12, max(8, len(util_sorted) * 1.2)))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, len(util_sorted) * 2.5 + 2)
    ax.axis('off')

    # Title
    ax.text(5, len(util_sorted) * 2.5 + 1.5, 'PRODUCTION CAPACITY - NEXT 60 DAYS',
            fontsize=18, weight='bold', ha='center', va='top',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='#34495e', edgecolor='none', alpha=0.9),
            color='white')

    # Draw each line's capacity box
    y_start = len(util_sorted) * 2.5 - 0.5
    box_height = 2.0

    for i, (idx, line) in enumerate(util_sorted.iterrows()):
        y = y_start - (i * box_height)

        # Determine status color and action
        util_pct = line['Utilization_Pct']
        if util_pct >= 100:
            color = '#e74c3c'  # Red
            icon = '⚠️'
            status_text = 'CRITICAL'
            action = 'Immediate action: Outsource or add shifts'
        elif util_pct >= 80:
            color = '#f39c12'  # Orange
            icon = '⚠️'
            status_text = 'WARNING'
            action = 'Monitor closely for delays'
        elif util_pct >= 60:
            color = '#2ecc71'  # Green
            icon = '✓'
            status_text = 'HEALTHY'
            action = 'Normal operations'
        else:
            color = '#3498db'  # Blue
            icon = '✓'
            status_text = 'AVAILABLE'
            action = 'Can accept rush orders'

        # Calculate days booked and free
        days_booked = min(line['Total_Busy_Days'], analysis_period_days)
        days_free = max(0, analysis_period_days - days_booked)

        # Draw background box
        rect = plt.Rectangle((0.5, y - 1.7), 9, 1.6,
                            facecolor=color, alpha=0.12, edgecolor=color, linewidth=2)
        ax.add_patch(rect)

        # Line name and capacity
        ax.text(0.7, y - 0.2,
                f"{icon} {line['Floor']} - {line['Floor_Description'][:30]}",
                fontsize=11, weight='bold', va='top', color=color)

        ax.text(0.7, y - 0.5,
                f"Capacity: {line['Daily_Capacity']:.0f} units/day",
                fontsize=9, va='top', color='#7f8c8d', style='italic')

        # Utilization bar (0-100% scale, but value can exceed 100%)
        bar_width = min(util_pct / 100 * 6, 6)  # Cap visual width at 6 units
        bar_rect = plt.Rectangle((2.8, y - 1.1), bar_width, 0.3,
                                facecolor=color, alpha=0.7, edgecolor=color, linewidth=1.5)
        ax.add_patch(bar_rect)

        # Utilization percentage on bar
        ax.text(2.8 + bar_width + 0.1, y - 0.95,
                f"{util_pct:.1f}% {status_text}",
                fontsize=10, weight='bold', va='center', color=color)

        # Statistics line
        ax.text(0.7, y - 1.35,
                f"{days_booked:.0f} days booked  |  {days_free:.0f} days free  |  "
                f"{line['Total_Orders']} orders  |  {line['In_Queue']} queued",
                fontsize=9, va='top', color='#2c3e50')

        # Action guidance
        ax.text(0.7, y - 1.6,
                f"→ {action}",
                fontsize=9, va='top', style='italic', color='#7f8c8d')

    # Summary footer
    total_orders = utilization_df['Total_Orders'].sum()
    avg_util = utilization_df['Utilization_Pct'].mean()
    bottlenecks = utilization_df[utilization_df['Utilization_Pct'] >= 80]
    available = utilization_df[utilization_df['Utilization_Pct'] < 60]

    footer_text = (f'Overall Capacity: {avg_util:.1f}% utilized  |  '
                  f'Total Orders: {total_orders}  |  '
                  f'Bottlenecks: {len(bottlenecks)}  |  '
                  f'Available Lines: {len(available)}')

    ax.text(5, 0.5, footer_text,
            fontsize=10, weight='bold', ha='center', va='top',
            bbox=dict(boxstyle='round,pad=0.4', facecolor='#ecf0f1', edgecolor='#bdc3c7'),
            color='#2c3e50')

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'capacity_dashboard.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    logger.info(f"Saved capacity dashboard to {chart_path}")

    return str(chart_path)


def create_interactive_swimlane_chart(schedule_df, utilization_df, days_to_show=30):
    """
    Create an interactive swimlane chart showing individual orders on each line.

    This addresses Option 4: Interactive Swimlane Chart
    Shows individual order bars, gaps between orders, order quantities.

    Args:
        schedule_df (pd.DataFrame): Production schedule with orders
        utilization_df (pd.DataFrame): Line utilization for sorting
        days_to_show (int): Number of days to display

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating interactive swimlane chart...")

    # Filter schedule to analysis period
    end_date = CURRENT_MONDAY + timedelta(days=days_to_show)
    visible_orders = schedule_df[
        (schedule_df['Start_Date'] < end_date) &
        (schedule_df['End_Date'] >= CURRENT_MONDAY)
    ].copy()

    # Sort lines by utilization (most loaded first)
    line_order = utilization_df.sort_values('Utilization_Pct', ascending=False)['Floor'].tolist()

    # Create figure
    fig, ax = plt.subplots(figsize=(14, max(6, len(line_order) * 0.8)))

    # Y-axis positions for each line
    y_positions = {floor: i for i, floor in enumerate(line_order)}

    # Plot orders as individual bars
    for _, order in visible_orders.iterrows():
        floor = order['Floor']
        if floor not in y_positions:
            continue

        y_pos = y_positions[floor]

        # Clip dates to visible range
        start_date = max(order['Start_Date'], CURRENT_MONDAY)
        end_date_clipped = min(order['End_Date'], end_date)

        # Calculate bar position and width
        start_num = mdates.date2num(start_date)
        end_num = mdates.date2num(end_date_clipped)
        width = end_num - start_num

        # Color by status
        if order['Status'] >= 15:
            color = '#3498db'  # Blue - in production
            alpha = 0.9
        else:
            color = '#f39c12'  # Orange - queued
            alpha = 0.7

        # Draw bar
        bar = ax.barh(y_pos, width, left=start_num, height=0.6,
                     color=color, alpha=alpha, edgecolor='black', linewidth=0.8)

        # Add order ID label (if bar is wide enough)
        if width > 1:  # If bar is wider than 1 day
            order_label = f"{order['Order_ID'][:10]}"
            ax.text(start_num + width/2, y_pos,
                   order_label,
                   ha='center', va='center', fontsize=7, weight='bold',
                   color='white' if order['Status'] >= 15 else '#2c3e50')

    # Format x-axis as dates
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')

    # Set x-axis limits
    ax.set_xlim(mdates.date2num(CURRENT_MONDAY), mdates.date2num(end_date))

    # Y-axis labels with line descriptions
    y_labels = []
    for floor in line_order:
        line_info = utilization_df[utilization_df['Floor'] == floor].iloc[0]
        label = f"{floor}\n{line_info['Floor_Description'][:25]}\n({line_info['Daily_Capacity']:.0f}/day)"
        y_labels.append(label)

    ax.set_yticks(range(len(line_order)))
    ax.set_yticklabels(y_labels, fontsize=8)

    # Labels and title
    ax.set_xlabel('Date', fontsize=11, weight='bold')
    ax.set_ylabel('Production Line', fontsize=11, weight='bold')
    ax.set_title(f'Production Swimlane - Individual Orders (Next {days_to_show} Days)\n'
                f'from {CURRENT_MONDAY.strftime("%Y-%m-%d")}',
                fontsize=14, weight='bold', pad=20)

    # Grid
    ax.grid(axis='x', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    # Legend
    legend_elements = [
        mpatches.Patch(color='#3498db', alpha=0.9, label='In Production (Status ≥ 15)'),
        mpatches.Patch(color='#f39c12', alpha=0.7, label='Queued (Status < 15)'),
        mpatches.Patch(facecolor='white', edgecolor='gray', label='Gap (Available)')
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=9)

    plt.tight_layout()

    # Save chart
    chart_path = OUTPUT_DIR / 'production_swimlane.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved swimlane chart to {chart_path}")

    return str(chart_path)


def create_critical_path_heatmap(schedule_df, utilization_df, analysis_period_days=60):
    """
    Create a critical path heatmap showing weekly capacity by line.

    This addresses Option 5: Critical Path Heatmap
    Shows weekly view with heat colors indicating utilization level.

    Args:
        schedule_df (pd.DataFrame): Production schedule
        utilization_df (pd.DataFrame): Line utilization summary
        analysis_period_days (int): Analysis period in days

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating critical path heatmap...")

    # Calculate weeks to show
    num_weeks = min(4, int(np.ceil(analysis_period_days / 7)))

    # Sort lines by utilization (worst first)
    line_order = utilization_df.sort_values('Utilization_Pct', ascending=False)['Floor'].tolist()

    # Create figure with extra space for overflow column
    fig, ax = plt.subplots(figsize=(14, max(6, len(line_order) * 0.7)))

    # Calculate weekly statistics for each line
    week_data = []
    for floor in line_order:
        floor_orders = schedule_df[schedule_df['Floor'] == floor]
        weekly_orders = []

        for week in range(num_weeks):
            week_start = CURRENT_MONDAY + timedelta(days=week * 7)
            week_end = week_start + timedelta(days=7)

            # Count orders active in this week
            week_orders = floor_orders[
                (floor_orders['Start_Date'] < week_end) &
                (floor_orders['End_Date'] > week_start)
            ]

            # Calculate days busy in this week
            days_busy = 0
            for _, order in week_orders.iterrows():
                overlap_start = max(order['Start_Date'], week_start)
                overlap_end = min(order['End_Date'], week_end)
                days_in_week = (overlap_end - overlap_start).days
                days_busy += days_in_week

            weekly_orders.append({
                'orders': len(week_orders),
                'days_busy': days_busy,
                'utilization': (days_busy / 7) * 100
            })

        week_data.append(weekly_orders)

    # Plot heatmap cells
    cell_width = 2.0
    cell_height = 0.8

    for i, (floor, weeks) in enumerate(zip(line_order, week_data)):
        y_pos = len(line_order) - i - 1
        line_info = utilization_df[utilization_df['Floor'] == floor].iloc[0]

        # Draw weekly cells
        for week_idx, week_info in enumerate(weeks):
            x_pos = week_idx * cell_width

            # Color by utilization (Week 1 gets enhanced coloring for high utilization)
            util = week_info['utilization']
            if week_idx == 0 and util >= 200:  # Week 1 extreme overload
                color = '#c0392b'  # Dark red
                alpha = 1.0
                text_color = 'white'
                edge_width = 3
            elif util >= 80:
                color = '#e74c3c'  # Red - critical
                alpha = 0.9
                text_color = 'white'
                edge_width = 1.5
            elif util >= 50:
                color = '#f39c12'  # Orange - normal
                alpha = 0.7
                text_color = 'white'
                edge_width = 1.5
            else:
                color = '#2ecc71'  # Green - available
                alpha = 0.5
                text_color = '#2c3e50'
                edge_width = 1.5

            # Draw cell
            rect = plt.Rectangle((x_pos, y_pos), cell_width * 0.95, cell_height,
                                facecolor=color, alpha=alpha, edgecolor='#2c3e50', linewidth=edge_width)
            ax.add_patch(rect)

            # Add order count and utilization
            ax.text(x_pos + cell_width/2, y_pos + cell_height * 0.6,
                   f"{week_info['orders']} orders",
                   ha='center', va='center', fontsize=9, weight='bold', color=text_color)

            ax.text(x_pos + cell_width/2, y_pos + cell_height * 0.25,
                   f"{util:.0f}%",
                   ha='center', va='center', fontsize=8, color=text_color)

        # Add overflow column at the end
        overflow_x = num_weeks * cell_width
        overflow_days = max(0, line_info['Total_Busy_Days'] - analysis_period_days)
        overflow_months = int(overflow_days / 30)

        if overflow_days > 0:
            # Determine overflow severity color
            if overflow_months >= 12:
                overflow_color = '#c0392b'  # Dark red - over a year
            elif overflow_months >= 6:
                overflow_color = '#e74c3c'  # Red - 6+ months
            elif overflow_months >= 3:
                overflow_color = '#f39c12'  # Orange - 3+ months
            else:
                overflow_color = '#f1c40f'  # Yellow - under 3 months

            rect = plt.Rectangle((overflow_x, y_pos), cell_width * 0.95, cell_height,
                                facecolor=overflow_color, alpha=0.8, edgecolor='#2c3e50',
                                linewidth=2, hatch='///')
            ax.add_patch(rect)

            # Calculate completion date
            completion_date = CURRENT_MONDAY + timedelta(days=int(line_info['Total_Busy_Days']))

            ax.text(overflow_x + cell_width/2, y_pos + cell_height * 0.6,
                   f"{overflow_months} months",
                   ha='center', va='center', fontsize=9, weight='bold', color='white')

            ax.text(overflow_x + cell_width/2, y_pos + cell_height * 0.25,
                   f"→ {completion_date.strftime('%b %y')}",
                   ha='center', va='center', fontsize=7, color='white')
        else:
            # No overflow - show checkmark
            rect = plt.Rectangle((overflow_x, y_pos), cell_width * 0.95, cell_height,
                                facecolor='#2ecc71', alpha=0.3, edgecolor='#2c3e50', linewidth=1)
            ax.add_patch(rect)

            ax.text(overflow_x + cell_width/2, y_pos + cell_height/2,
                   '✓ Clear',
                   ha='center', va='center', fontsize=10, weight='bold', color='#27ae60')

    # Add week labels at top
    for week_idx in range(num_weeks):
        week_start = CURRENT_MONDAY + timedelta(days=week_idx * 7)
        week_label = f"Week {week_idx + 1}\n{week_start.strftime('%b %d')}"
        ax.text(week_idx * cell_width + cell_width/2, len(line_order) + 0.3,
               week_label,
               ha='center', va='bottom', fontsize=10, weight='bold')

    # Add overflow column header
    overflow_x = num_weeks * cell_width
    ax.text(overflow_x + cell_width/2, len(line_order) + 0.3,
           'Overflow\nBacklog',
           ha='center', va='bottom', fontsize=10, weight='bold', color='#e74c3c')

    # Add line labels on left with total days
    for i, floor in enumerate(line_order):
        y_pos = len(line_order) - i - 1
        line_info = utilization_df[utilization_df['Floor'] == floor].iloc[0]

        # Status indicator
        if line_info['Utilization_Pct'] >= 500:
            status = '⚠️⚠️ EXTREME'
        elif line_info['Utilization_Pct'] >= 300:
            status = '⚠️ CRITICAL'
        elif line_info['Utilization_Pct'] >= 100:
            status = '⚠️ OVERLOAD'
        elif line_info['Utilization_Pct'] >= 80:
            status = '⚠️ NEAR LIMIT'
        elif line_info['Utilization_Pct'] < 50:
            status = '✓ AVAILABLE'
        else:
            status = ''

        label = f"{floor}\n{line_info['Total_Busy_Days']:.0f} days\n{status}"
        ax.text(-0.3, y_pos + cell_height/2, label,
               ha='right', va='center', fontsize=9, weight='bold')

    # Set limits and remove axes (expanded for overflow column)
    ax.set_xlim(-0.5, (num_weeks + 1) * cell_width)
    ax.set_ylim(-0.2, len(line_order) + 0.8)
    ax.axis('off')

    # Title
    ax.text((num_weeks + 1) * cell_width / 2, len(line_order) + 1.2,
            'Weekly Capacity Heatmap with Backlog Overflow\n(Week 1 shows current surge intensity)',
            fontsize=14, weight='bold', ha='center', va='bottom')

    # Legend at bottom
    legend_y = -0.8
    legend_elements = [
        ('Critical (≥80%)', '#e74c3c'),
        ('Normal (50-80%)', '#f39c12'),
        ('Available (<50%)', '#2ecc71')
    ]

    for idx, (label, color) in enumerate(legend_elements):
        x_pos = idx * 3
        rect = plt.Rectangle((x_pos, legend_y), 0.4, 0.3,
                            facecolor=color, alpha=0.8, edgecolor='black', linewidth=1)
        ax.add_patch(rect)
        ax.text(x_pos + 0.6, legend_y + 0.15, label,
               ha='left', va='center', fontsize=9)

    plt.tight_layout()

    # Save chart
    chart_path = OUTPUT_DIR / 'critical_path_heatmap.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    logger.info(f"Saved critical path heatmap to {chart_path}")

    return str(chart_path)


def create_weekly_forecast_data(schedule_df):
    """
    Create a 7-day forecast with daily revenue rollup and top customers.

    Args:
        schedule_df (pd.DataFrame): Production schedule

    Returns:
        tuple: (forecast_data list, top_customers DataFrame)
    """
    logger.info("Creating 7-day forecast data...")

    # Get next 7 days starting from current Monday
    forecast_days = []
    for day_offset in range(7):
        forecast_date = CURRENT_MONDAY + timedelta(days=day_offset)

        # Find orders completing on this day
        completing_orders = schedule_df[schedule_df['End_Date'] == forecast_date]

        # Count orders and calculate revenue
        order_count = len(completing_orders)
        revenue = completing_orders['Order_Value'].sum() if order_count > 0 else 0
        active_lines = completing_orders['Floor'].nunique() if order_count > 0 else 0

        # Day name
        day_name = forecast_date.strftime('%a')

        # Weekend indicator
        is_weekend = day_name in ['Sat', 'Sun']

        forecast_days.append({
            'date': forecast_date,
            'day_name': day_name,
            'is_weekend': is_weekend,
            'order_count': order_count,
            'revenue': revenue,
            'active_lines': active_lines
        })

    # Get top customers receiving orders in next 7 days
    week_end = CURRENT_MONDAY + timedelta(days=7)
    week_orders = schedule_df[
        (schedule_df['End_Date'] >= CURRENT_MONDAY) &
        (schedule_df['End_Date'] < week_end)
    ].copy()

    # NOTE: We don't have customer names in the schedule, so we'll use order numbers as proxy
    # Group by order number prefix (first part before dash) as a customer proxy
    if len(week_orders) > 0:
        week_orders['Customer_Proxy'] = week_orders['Order_Number'].astype(str).str[:4]
        top_customers = week_orders.groupby('Customer_Proxy').agg({
            'Order_ID': 'count',
            'Order_Value': 'sum'
        }).sort_values('Order_Value', ascending=False).head(5)
        top_customers.columns = ['Order_Count', 'Order_Value']  # Rename columns directly
    else:
        top_customers = pd.DataFrame(columns=['Order_Count', 'Order_Value'])

    return forecast_days, top_customers


def generate_pdf_report(schedule_df, utilization_df, gantt_path, util_chart_path,
                        backlog_overflow_path=None, capacity_dashboard_path=None,
                        swimlane_path=None, heatmap_path=None):
    """
    Generate a comprehensive PDF report for production scheduling analysis.

    Args:
        schedule_df (pd.DataFrame): Full production schedule
        utilization_df (pd.DataFrame): Line utilization summary
        gantt_path (str): Path to Gantt chart image
        util_chart_path (str): Path to utilization chart image
        backlog_overflow_path (str): Path to backlog overflow timeline (optional)
        capacity_dashboard_path (str): Path to capacity dashboard image (optional)
        swimlane_path (str): Path to swimlane chart image (optional)
        heatmap_path (str): Path to heatmap image (optional)
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pdf_path = OUTPUT_DIR / f'production_scheduling_report_{datetime.now().strftime("%Y%m%d")}.pdf'

    logger.info(f"Generating PDF report: {pdf_path}")

    # Create PDF document
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        rightMargin=0.75*inch,
        leftMargin=0.75*inch,
        topMargin=0.75*inch,
        bottomMargin=0.75*inch
    )

    elements = []

    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#34495e'),
        spaceAfter=12,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )

    normal_style = styles['Normal']

    # Title
    title = Paragraph("Production Scheduling Analysis", title_style)
    elements.append(title)

    # Report metadata
    date_text = Paragraph(
        f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/>"
        f"<b>Analysis Date:</b> {CURRENT_DATE.strftime('%Y-%m-%d')}<br/>"
        f"<b>Reference Monday:</b> {CURRENT_MONDAY.strftime('%Y-%m-%d')}",
        normal_style
    )
    elements.append(date_text)
    elements.append(Spacer(1, 0.3*inch))

    # Executive Summary with Financial Impact
    elements.append(Paragraph("Executive Summary - Financial Impact", heading_style))

    in_production = len(schedule_df[schedule_df['Status'] >= 15])
    in_queue = len(schedule_df[schedule_df['Status'] < 15])
    total_orders = len(schedule_df)
    total_value = schedule_df['Order_Value'].sum()
    avg_revenue_per_order = total_value / total_orders if total_orders > 0 else 0

    # Find most loaded line
    most_loaded = utilization_df.iloc[0]

    # Calculate at-risk orders (those beyond 90 days)
    ninety_days_out = CURRENT_MONDAY + timedelta(days=90)
    at_risk_orders = schedule_df[schedule_df['End_Date'] > ninety_days_out]
    at_risk_count = len(at_risk_orders)
    at_risk_revenue = at_risk_orders['Order_Value'].sum()
    at_risk_pct = (at_risk_count / total_orders * 100) if total_orders > 0 else 0

    summary_data = [
        ['Metric', 'Value'],
        ['Total Active Orders', f"{total_orders:,}"],
        ['Total Order Value', f"R {total_value:,.2f}"],
        ['Average Revenue per Order', f"R {avg_revenue_per_order:,.0f}"],
        ['', ''],  # Spacer row
        ['At-Risk Orders (>90 days) ⚠️', f"{at_risk_count:,} ({at_risk_pct:.1f}%)"],
        ['At-Risk Revenue ⚠️', f"R {at_risk_revenue:,.2f}"],
        ['', ''],  # Spacer row
        ['In Production (Status ≥ 15)', f"{in_production:,}"],
        ['In Queue (Status < 15)', f"{in_queue:,}"],
        ['Production Lines Active', f"{len(utilization_df):,}"],
        ['Most Loaded Line', f"{most_loaded['Floor']} ({most_loaded['Utilization_Pct']:.1f}%)"],
    ]

    summary_table = Table(summary_data, colWidths=[3.5*inch, 2.5*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (1, 1), (1, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
    ]))

    elements.append(summary_table)
    elements.append(Spacer(1, 0.3*inch))

    # NEW: Backlog Overflow Timeline (PRIMARY VISUALIZATION - replaces Gantt)
    if backlog_overflow_path and Path(backlog_overflow_path).exists():
        backlog_section = []
        backlog_section.append(Paragraph("Backlog Overflow Timeline - Critical View", heading_style))
        backlog_section.append(Spacer(1, 0.1*inch))
        backlog_section.append(Paragraph(
            "<i>Shows the true scale of the backlog problem: current 60-day period (solid) vs. overflow extending into future (hatched). "
            "Completion dates show when each line will actually clear its backlog.</i>",
            normal_style
        ))
        backlog_section.append(Spacer(1, 0.1*inch))
        img = Image(backlog_overflow_path, width=6.5*inch, height=4.5*inch)
        backlog_section.append(img)
        backlog_section.append(Spacer(1, 0.2*inch))

        elements.append(KeepTogether(backlog_section))

    # Page break before Critical Path Heatmap (PROMOTED - was page 4, now page 2)
    elements.append(PageBreak())

    # Critical Path Heatmap - PROMOTED to Page 2
    if heatmap_path and Path(heatmap_path).exists():
        elements.append(Paragraph("Critical Path Heatmap - Weekly View with Overflow", heading_style))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph(
            "<i>Week-by-week capacity heatmap showing utilization levels, order counts, and overflow column with months until backlog clears. "
            "Week 1 highlighted for current surge intensity.</i>",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))
        img = Image(heatmap_path, width=6.5*inch, height=3.9*inch)
        elements.append(img)
        elements.append(Spacer(1, 0.2*inch))

    # Page break before Capacity Dashboard
    elements.append(PageBreak())

    # Capacity Utilization Dashboard (Page 3)
    if capacity_dashboard_path and Path(capacity_dashboard_path).exists():
        elements.append(Paragraph("Capacity Utilization Dashboard", heading_style))
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph(
            "<i>Executive view showing utilization bars, days booked/free, and actionable recommendations per line.</i>",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))
        img = Image(capacity_dashboard_path, width=6.5*inch, height=5.2*inch)
        elements.append(img)
        elements.append(Spacer(1, 0.2*inch))

    # Page break before Line Utilization
    elements.append(PageBreak())

    # Line Utilization Table (Page 4)
    elements.append(Paragraph("Line Utilization Summary", heading_style))
    elements.append(Spacer(1, 0.1*inch))

    util_display = utilization_df[[
        'Floor', 'Floor_Description', 'Total_Orders', 'In_Production', 'In_Queue',
        'Days_To_Clear_Queue', 'Utilization_Pct'
    ]].copy()

    util_display['Utilization_Pct'] = util_display['Utilization_Pct'].apply(lambda x: f"{x:.1f}%")

    # Prepare table data with wrapped description cells
    util_table_data = [['Floor', 'Description', 'Orders', 'In Prod', 'Queued', 'Days to Clear', 'Utilization']]

    # Style for description text wrapping
    desc_style = ParagraphStyle(
        'DescriptionStyle',
        parent=normal_style,
        fontSize=8,
        leading=10,
        wordWrap='LTR'
    )

    # Build table rows with Paragraph objects for description column
    for idx, row in util_display.iterrows():
        util_table_data.append([
            row['Floor'],
            Paragraph(str(row['Floor_Description']), desc_style),  # Wrap description
            row['Total_Orders'],
            row['In_Production'],
            row['In_Queue'],
            row['Days_To_Clear_Queue'],
            row['Utilization_Pct']
        ])

    util_table = Table(util_table_data, colWidths=[0.6*inch, 1.8*inch, 0.7*inch, 0.7*inch, 0.7*inch, 1*inch, 1*inch])
    util_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16a085')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (2, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),  # Vertical alignment
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('TOPPADDING', (0, 1), (-1, -1), 6),  # Add padding for wrapped text
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))

    elements.append(util_table)
    elements.append(Spacer(1, 0.3*inch))

    # Understanding Utilization Calculation
    utilization_explanation = []

    utilization_explanation.append(Paragraph("Understanding Utilization Calculation", heading_style))
    utilization_explanation.append(Spacer(1, 0.1*inch))

    # Get the most loaded line (first row, already sorted by utilization descending)
    most_loaded = utilization_df.iloc[0]

    utilization_explanation.append(Paragraph(
        f"<b>Example: {most_loaded['Floor']} ({most_loaded['Floor_Description']})</b>",
        normal_style
    ))
    utilization_explanation.append(Spacer(1, 0.05*inch))

    utilization_explanation.append(Paragraph(
        f"• <b>Total orders queued:</b> {most_loaded['Total_Orders']} orders<br/>"
        f"• <b>Total work scheduled:</b> {most_loaded['Total_Busy_Days']:.0f} days<br/>"
        f"• <b>Available time:</b> 60 days (analysis window)<br/>"
        f"• <b>Utilization:</b> {most_loaded['Total_Busy_Days']:.0f}/60 = {most_loaded['Utilization_Pct']:.1f}%<br/>"
        f"• <b>Days to clear queue:</b> {most_loaded['Days_To_Clear_Queue']:.0f} calendar days",
        normal_style
    ))
    utilization_explanation.append(Spacer(1, 0.1*inch))

    utilization_explanation.append(Paragraph(
        "<i>Note: Utilization >100% indicates backlog exceeds available capacity. "
        f"A {most_loaded['Utilization_Pct']:.1f}% utilization means the line has "
        f"{most_loaded['Utilization_Pct']/100:.1f}× more work scheduled than can be completed "
        "in the 60-day analysis period.</i>",
        normal_style
    ))

    elements.append(KeepTogether(utilization_explanation))
    elements.append(Spacer(1, 0.3*inch))

    # Bottleneck Analysis
    bottleneck_section = []

    bottleneck_section.append(Paragraph("Bottleneck Analysis", heading_style))
    bottleneck_section.append(Spacer(1, 0.1*inch))

    # Identify overloaded lines (>80% utilization)
    overloaded = utilization_df[utilization_df['Utilization_Pct'] >= 80]

    if len(overloaded) > 0:
        bottleneck_section.append(Paragraph(
            f"<b>⚠️ {len(overloaded)} production line(s) are overloaded (≥80% utilization):</b>",
            normal_style
        ))
        bottleneck_section.append(Spacer(1, 0.1*inch))

        for _, line in overloaded.iterrows():
            bottleneck_section.append(Paragraph(
                f"• <b>{line['Floor']} - {line['Floor_Description']}</b>: "
                f"{line['Utilization_Pct']:.1f}% utilization, "
                f"{line['Days_To_Clear_Queue']:.0f} days to clear queue, "
                f"{line['Total_Orders']} orders",
                normal_style
            ))

        bottleneck_section.append(Spacer(1, 0.15*inch))
        bottleneck_section.append(Paragraph(
            "<b>Recommended Actions:</b><br/>"
            "1. Consider overtime or weekend shifts for overloaded lines<br/>"
            "2. Evaluate if orders can be reassigned to underutilized lines<br/>"
            "3. Communicate realistic delivery dates to customers<br/>"
            "4. Prioritize high-value orders on congested lines",
            normal_style
        ))
    else:
        bottleneck_section.append(Paragraph(
            "✓ <b>No critical bottlenecks identified.</b> All lines are operating within capacity.",
            normal_style
        ))

    elements.append(KeepTogether(bottleneck_section))
    elements.append(Spacer(1, 0.3*inch))

    # Page break before Next 7 Days Forecast
    elements.append(PageBreak())

    # Next 7 Days Forecast - Daily Revenue Rollup (Page 5 - replaces order-by-order table)
    forecast_section = []

    forecast_section.append(Paragraph("Next 7 Days Forecast - Daily Revenue Rollup", heading_style))
    forecast_section.append(Spacer(1, 0.1*inch))

    # Generate forecast data using helper function
    forecast_days, top_customers = create_weekly_forecast_data(schedule_df)

    # Calculate weekly totals
    total_orders = sum(day['order_count'] for day in forecast_days)
    total_revenue = sum(day['revenue'] for day in forecast_days)
    workday_count = sum(1 for day in forecast_days if not day['is_weekend'])

    forecast_section.append(Paragraph(
        f"<b>Weekly Summary:</b> {total_orders} orders completing, R {total_revenue:,.0f} total revenue over {workday_count} working days.",
        normal_style
    ))
    forecast_section.append(Spacer(1, 0.15*inch))

    # Daily forecast table
    forecast_table_data = [['Date', 'Day', 'Orders', 'Revenue', 'Active Lines']]

    for day in forecast_days:
        date_str = day['date'].strftime('%Y-%m-%d')
        day_name = day['day_name']

        if day['is_weekend']:
            # Gray out weekends
            forecast_table_data.append([
                date_str,
                f"{day_name} (Weekend)",
                '-',
                '-',
                '-'
            ])
        else:
            forecast_table_data.append([
                date_str,
                day_name,
                f"{day['order_count']}",
                f"R {day['revenue']:,.0f}",
                f"{day['active_lines']}"
            ])

    # Add total row
    forecast_table_data.append([
        'TOTAL',
        f'{workday_count} workdays',
        f"{total_orders}",
        f"R {total_revenue:,.0f}",
        '-'
    ])

    forecast_table = Table(forecast_table_data, colWidths=[1.3*inch, 1.4*inch, 0.9*inch, 1.3*inch, 1.1*inch])
    forecast_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16a085')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (2, 1), (4, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -2), colors.lightgrey),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, -1), (-1, -1), colors.whitesmoke),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
    ]))

    forecast_section.append(forecast_table)
    forecast_section.append(Spacer(1, 0.2*inch))

    # Top customers section
    if len(top_customers) > 0:
        forecast_section.append(Paragraph("<b>Top Customers This Week (by order value):</b>", normal_style))
        forecast_section.append(Spacer(1, 0.1*inch))

        top_cust_data = [['Customer ID', 'Order Count', 'Total Value']]
        for cust_id, row in top_customers.iterrows():
            top_cust_data.append([
                cust_id,
                f"{int(row['Order_Count'])}",
                f"R {row['Order_Value']:,.0f}"
            ])

        top_cust_table = Table(top_cust_data, colWidths=[1.5*inch, 1.3*inch, 1.5*inch])
        top_cust_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e67e22')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 1), (2, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
        ]))

        forecast_section.append(top_cust_table)

    elements.append(KeepTogether(forecast_section))
    elements.append(Spacer(1, 0.3*inch))

    # Page break before Appendix
    elements.append(PageBreak())

    # APPENDIX: Original Gantt Chart (moved from Page 1)
    appendix_section = []

    appendix_section.append(Paragraph("Appendix: Traditional Gantt Chart", heading_style))
    appendix_section.append(Spacer(1, 0.1*inch))
    appendix_section.append(Paragraph(
        "<i>Traditional Gantt chart view of production schedule. Note: With extreme utilization levels (500-800%), "
        "all lines appear as solid blocks. See Backlog Overflow Timeline (Page 1) for more actionable view.</i>",
        normal_style
    ))
    appendix_section.append(Spacer(1, 0.1*inch))

    if Path(gantt_path).exists():
        img = Image(gantt_path, width=6.5*inch, height=3.9*inch)
        appendix_section.append(img)
        appendix_section.append(Spacer(1, 0.2*inch))

    # Line Utilization Chart (also in appendix)
    appendix_section.append(Paragraph("Line Utilization Bar Chart", heading_style))
    appendix_section.append(Spacer(1, 0.1*inch))

    if Path(util_chart_path).exists():
        img = Image(util_chart_path, width=6*inch, height=3.6*inch)
        appendix_section.append(img)

    elements.append(KeepTogether(appendix_section))

    # Build PDF
    doc.build(elements)

    logger.info(f"✓ PDF report generated: {pdf_path}")

    return str(pdf_path)


def main():
    """
    Main execution function for production scheduling analysis.
    """
    global CURRENT_DATE, CURRENT_MONDAY

    logger.info("=" * 80)
    logger.info("PRODUCTION SCHEDULING ANALYSIS - Time Clothing")
    logger.info("=" * 80)

    try:
        # Set date constants based on SFTP data timestamp
        CURRENT_DATE = get_sftp_data_date()
        CURRENT_MONDAY = CURRENT_DATE - timedelta(days=CURRENT_DATE.weekday())
        logger.info(f"Using SFTP data date: {CURRENT_DATE.strftime('%Y-%m-%d')}")
        logger.info(f"Week starting Monday: {CURRENT_MONDAY.strftime('%Y-%m-%d')}")

        # Load data
        orders_df = load_orders_data()
        capacity_df = load_floor_capacity_data()
        working_days_set = load_working_days_calendar()

        # Prepare orders for scheduling
        prepared_orders = prepare_orders_for_scheduling(orders_df, capacity_df)

        # Calculate production schedule (with working days calendar)
        schedule_df = calculate_production_schedule(prepared_orders, CURRENT_MONDAY, working_days_set)

        # Calculate line utilization
        utilization_df = calculate_line_utilization(schedule_df)

        # Display results to console
        print("\n" + "=" * 80)
        print(" PRODUCTION SCHEDULING SUMMARY")
        print("=" * 80)
        print(f"Analysis Date: {CURRENT_DATE.strftime('%Y-%m-%d')}")
        print(f"Reference Monday: {CURRENT_MONDAY.strftime('%Y-%m-%d')}")
        print(f"Total Active Orders: {len(schedule_df):,}")
        print(f"  - In Production (Status >= 15): {len(schedule_df[schedule_df['Status'] >= 15]):,}")
        print(f"  - In Queue (Status < 15): {len(schedule_df[schedule_df['Status'] < 15]):,}")
        print("=" * 80)

        # Display line utilization
        print("\n LINE UTILIZATION SUMMARY")
        print("=" * 80)
        print(utilization_df.to_string(index=False))
        print("=" * 80)

        # Identify bottlenecks
        overloaded = utilization_df[utilization_df['Utilization_Pct'] >= 80]
        if len(overloaded) > 0:
            print(f"\n⚠️  BOTTLENECK ALERT: {len(overloaded)} line(s) overloaded (>=80% utilization)")
            for _, line in overloaded.iterrows():
                print(f"  - {line['Floor']} ({line['Floor_Description']}): {line['Utilization_Pct']:.1f}%")

        # Save CSV reports
        # Add human-readable tier label for CSV export
        schedule_export = schedule_df.copy()
        tier_labels = {1: 'Tier 1: IN_STOCK', 2: 'Tier 2: ON_ORDER', 3: 'Tier 3: NOT_ORDERED'}
        schedule_export['Fabric_Tier_Label'] = schedule_export['Fabric_Tier'].map(tier_labels)

        save_report_to_csv(schedule_export, 'production_schedule.csv')
        save_report_to_csv(utilization_df, 'line_utilization.csv')

        # Generate charts
        gantt_path = create_gantt_chart(schedule_df)
        util_chart_path = create_utilization_chart(utilization_df)

        # Generate new advanced visualizations (Options 1, 3, 4, 5)
        backlog_overflow_path = create_backlog_overflow_timeline(schedule_df, utilization_df)
        capacity_dashboard_path = create_capacity_utilization_dashboard(utilization_df, schedule_df)
        swimlane_path = create_interactive_swimlane_chart(schedule_df, utilization_df)
        heatmap_path = create_critical_path_heatmap(schedule_df, utilization_df)

        # Generate PDF report (with new charts)
        pdf_path = generate_pdf_report(
            schedule_df, utilization_df, gantt_path, util_chart_path,
            backlog_overflow_path, capacity_dashboard_path, swimlane_path, heatmap_path
        )

        logger.info("\n✓ Analysis complete. All reports saved to analyses/output/")
        logger.info(f"✓ PDF report: {pdf_path}")

        print("\n" + "=" * 80)
        print(" ANALYSIS COMPLETE")
        print("=" * 80)
        print(f"Reports saved to: {OUTPUT_DIR}")
        print("  - production_schedule.csv")
        print("  - line_utilization.csv")
        print("  - backlog_overflow_timeline.png (NEW: Option 1 - Backlog Scale)")
        print("  - capacity_dashboard.png (NEW: Option 3 - Executive Dashboard)")
        print("  - production_swimlane.png (NEW: Option 4 - Order-level Detail)")
        print("  - critical_path_heatmap.png (NEW: Option 5 - Weekly Heatmap)")
        print("  - production_gantt_chart.png (moved to Appendix)")
        print("  - line_utilization.png (moved to Appendix)")
        print(f"  - {Path(pdf_path).name}")
        print("\nPDF Structure (reordered for maximum impact):")
        print("  Page 1: Executive Summary + Backlog Overflow Timeline")
        print("  Page 2: Critical Path Heatmap (promoted)")
        print("  Page 3: Capacity Utilization Dashboard")
        print("  Page 4: Line Utilization Summary + Understanding Utilization")
        print("  Page 5: Next 7 Days Forecast (replaces order-by-order table)")
        print("  Page 6: Bottleneck Analysis")
        print("  Appendix: Traditional Gantt + Utilization Bar Chart")
        print("=" * 80)

    except FileNotFoundError as e:
        logger.error(f"Required file not found: {e}")
        raise
    except Exception as e:
        logger.error(f"Error during analysis: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
