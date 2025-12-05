#!/usr/bin/env python3
"""
Cross-Domain Analysis: Debtors + Production Scheduling
Time Clothing Business Analysis System

Integrates customer credit risk with production scheduling
to provide actionable insights for working capital, priority optimization,
and risk management.

Six Core Analyses:
1. Customer Creditworthiness vs Production Priority
2. Cash Flow Forecasting
3. Customer Delivery Risk Score
4. Revenue at Risk Analysis
5. Customer Lifetime Value vs Production Allocation
6. Payment Performance by Production Line/Product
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
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns

# Import Phase 1 and Phase 2 functions
from debtors_analysis import load_debtors_data, calculate_credit_utilization, classify_risk
from production_scheduling import (
    load_orders_data,
    load_floor_capacity_data,
    prepare_orders_for_scheduling,
    calculate_production_schedule,
    CURRENT_DATE,
    CURRENT_MONDAY
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
INVOICES_CSV = PROJECT_ROOT / "csvs/finance/invoices_and_debtors/yearly_invoices.csv"
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# Business constants
DEFAULT_PAYMENT_TERMS_DAYS = 30


def load_invoices_data():
    """
    Load invoice history for LTV and payment analysis.

    Returns:
        pd.DataFrame: Invoice data with date columns parsed
    """
    if not INVOICES_CSV.exists():
        logger.warning(f"Invoices file not found: {INVOICES_CSV}")
        return pd.DataFrame()

    logger.info(f"Loading invoices data from {INVOICES_CSV}")

    try:
        df = pd.read_csv(INVOICES_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        logger.warning("UTF-8 encoding failed, trying latin-1")
        df = pd.read_csv(INVOICES_CSV, encoding='latin-1')

    # Parse date columns
    date_cols = [col for col in df.columns if 'date' in col.lower()]
    for col in date_cols:
        try:
            df[col] = pd.to_datetime(df[col], format='%d/%m/%Y', errors='coerce')
        except:
            logger.warning(f"Could not parse date column: {col}")

    logger.info(f"Loaded {len(df)} invoice records")
    return df


def merge_cross_domain_data(orders_df, debtors_df, schedule_df):
    """
    Merge orders, debtors, and production schedule into unified dataset.

    This is the foundation for all cross-domain analyses.

    Args:
        orders_df: Raw orders data with Debtor field
        debtors_df: Customer credit data with Account number
        schedule_df: Production schedule with dates and queue positions

    Returns:
        pd.DataFrame: Unified cross-domain dataset
    """
    logger.info("Merging cross-domain data...")

    # Step 1: Extract debtor codes from raw orders
    # Schedule has Order_Number field we can link to orders.csv
    order_debtor_map = orders_df[['Order number', 'Debtor', 'Name']].copy()
    order_debtor_map = order_debtor_map.drop_duplicates(subset=['Order number'])

    # Step 2: Merge schedule with debtor codes
    merged = schedule_df.merge(
        order_debtor_map,
        left_on='Order_Number',
        right_on='Order number',
        how='left'
    )

    # Step 3: Merge with debtors master to get credit info
    merged = merged.merge(
        debtors_df[[
            'Account number', 'Balance', 'Credit_Limit', 'Credit_Used_Pct',
            'Risk_Category', 'Avg_Days_Pay'
        ]],
        left_on='Debtor',
        right_on='Account number',
        how='left',
        suffixes=('_order', '_debtor')
    )

    # Step 4: Calculate derived fields
    merged['Days_Until_Production_Complete'] = (merged['End_Date'] - CURRENT_DATE).dt.days
    merged['Expected_Invoice_Date'] = merged['End_Date']
    merged['Expected_Payment_Date'] = merged['End_Date'] + pd.to_timedelta(
        DEFAULT_PAYMENT_TERMS_DAYS + merged['Avg_Days_Pay'], unit='D'
    )
    merged['Days_Until_Payment'] = (merged['Expected_Payment_Date'] - CURRENT_DATE).dt.days

    logger.info(f"Merged dataset: {len(merged)} orders with customer credit data")
    logger.info(f"Missing debtor link: {merged['Debtor'].isna().sum()} orders")
    logger.info(f"Missing credit data: {merged['Risk_Category'].isna().sum()} orders")

    return merged


def calculate_customer_ltv(invoices_df):
    """
    Calculate Customer Lifetime Value from invoice history.

    LTV Components:
    - Total Revenue: Sum of all invoices
    - Order Count: Unique order numbers
    - Order Frequency: Orders per month
    - Customer Tenure: Months since first order
    - Recent Activity: Has ordered in last 90 days

    Args:
        invoices_df: Invoice history data

    Returns:
        pd.DataFrame: LTV metrics per customer
    """
    if invoices_df.empty:
        logger.warning("No invoice data available for LTV calculation")
        return pd.DataFrame()

    logger.info("Calculating Customer Lifetime Value...")

    # Find account number and selling price columns
    account_col = [col for col in invoices_df.columns if 'account' in col.lower() and 'number' in col.lower()]
    order_col = [col for col in invoices_df.columns if 'order' in col.lower() and 'number' in col.lower()]
    price_cols = [col for col in invoices_df.columns if 'selling' in col.lower() or 'price' in col.lower() or 'value' in col.lower()]
    date_col = [col for col in invoices_df.columns if 'document' in col.lower() and 'date' in col.lower()]
    qty_col = [col for col in invoices_df.columns if 'qty' in col.lower() or 'quantity' in col.lower()]

    if not account_col or not order_col:
        logger.warning("Cannot calculate LTV: missing account or order columns")
        return pd.DataFrame()

    account_col = account_col[0]
    order_col = order_col[0]
    price_col = price_cols[0] if price_cols else None
    date_col = date_col[0] if date_col else None
    qty_col = qty_col[0] if qty_col else None

    # Calculate revenue per invoice
    if price_col and qty_col:
        invoices_df['Invoice_Value'] = pd.to_numeric(invoices_df[price_col], errors='coerce') * pd.to_numeric(invoices_df[qty_col], errors='coerce')
    elif price_col:
        invoices_df['Invoice_Value'] = pd.to_numeric(invoices_df[price_col], errors='coerce')
    else:
        invoices_df['Invoice_Value'] = 0

    # Aggregate by customer
    ltv_metrics = invoices_df.groupby(account_col).agg({
        order_col: lambda x: x.nunique(),  # Unique orders
        'Invoice_Value': 'sum',  # Total revenue
        date_col: ['min', 'max', 'count'] if date_col else 'count'
    }).reset_index()

    # Flatten column names
    ltv_metrics.columns = [
        'Account_Number', 'Order_Count', 'Total_Revenue',
        'First_Order_Date', 'Last_Order_Date', 'Invoice_Count'
    ] if date_col else ['Account_Number', 'Order_Count', 'Total_Revenue', 'Invoice_Count']

    if date_col:
        # Calculate tenure and frequency
        ltv_metrics['Customer_Tenure_Days'] = (ltv_metrics['Last_Order_Date'] - ltv_metrics['First_Order_Date']).dt.days
        ltv_metrics['Customer_Tenure_Months'] = ltv_metrics['Customer_Tenure_Days'] / 30.0
        ltv_metrics['Orders_Per_Month'] = ltv_metrics['Order_Count'] / ltv_metrics['Customer_Tenure_Months'].replace(0, 1)
        ltv_metrics['Recent_Customer'] = (CURRENT_DATE - ltv_metrics['Last_Order_Date']).dt.days <= 90
    else:
        ltv_metrics['Customer_Tenure_Months'] = 0
        ltv_metrics['Orders_Per_Month'] = 0
        ltv_metrics['Recent_Customer'] = False

    # Calculate LTV score (normalized)
    ltv_metrics['LTV_Score'] = (
        ltv_metrics['Total_Revenue'] / ltv_metrics['Total_Revenue'].max() * 0.5 +
        ltv_metrics['Order_Count'] / ltv_metrics['Order_Count'].max() * 0.3 +
        (ltv_metrics['Orders_Per_Month'] / ltv_metrics['Orders_Per_Month'].max()).fillna(0) * 0.2
    )

    # Tier customers
    ltv_metrics['LTV_Tier'] = pd.cut(
        ltv_metrics['LTV_Score'],
        bins=[0, 0.3, 0.6, 1.0],
        labels=['Tier 3 (Low)', 'Tier 2 (Medium)', 'Tier 1 (High)'],
        include_lowest=True
    )

    logger.info(f"Calculated LTV for {len(ltv_metrics)} customers")
    logger.info(f"Tier 1 (High LTV): {(ltv_metrics['LTV_Tier'] == 'Tier 1 (High)').sum()} customers")
    logger.info(f"Tier 2 (Medium LTV): {(ltv_metrics['LTV_Tier'] == 'Tier 2 (Medium)').sum()} customers")
    logger.info(f"Tier 3 (Low LTV): {(ltv_metrics['LTV_Tier'] == 'Tier 3 (Low)').sum()} customers")

    return ltv_metrics


# ============================================================================
# ANALYSIS #1: Customer Creditworthiness vs Production Priority
# ============================================================================

def analyze_creditworthiness_vs_priority(merged_df):
    """
    Flag orders in production queue from high-risk credit customers.

    Identifies:
    - Orders from Over Limit customers
    - Orders from Near Limit customers
    - At-risk revenue in production
    - Recommended actions

    Args:
        merged_df: Unified cross-domain dataset

    Returns:
        dict: Analysis results with high_risk_orders DataFrame and metrics
    """
    logger.info("=" * 80)
    logger.info("ANALYSIS #1: Customer Creditworthiness vs Production Priority")
    logger.info("=" * 80)

    # Filter for orders in production or queue (not completed)
    active_orders = merged_df[merged_df['Status'] < 20].copy()

    # Categorize by risk and production status
    high_risk_categories = ['Over Limit', 'Near Limit']
    high_risk_orders = active_orders[active_orders['Risk_Category'].isin(high_risk_categories)].copy()

    # Add action recommendations
    def recommend_action(row):
        if pd.isna(row['Risk_Category']):
            return 'Review - No Credit Data'
        elif row['Risk_Category'] == 'Over Limit':
            if row['Queue_Position'] == 0:
                return 'URGENT: Hold Production - Customer Over Limit'
            else:
                return 'URGENT: Require Prepayment Before Production'
        elif row['Risk_Category'] == 'Near Limit':
            if row['Queue_Position'] == 0:
                return 'Monitor: Expedite Collection on Existing Balance'
            else:
                return 'Caution: Consider Partial Prepayment'
        else:
            return 'No Action Required'

    high_risk_orders['Recommended_Action'] = high_risk_orders.apply(recommend_action, axis=1)

    # Calculate metrics
    total_at_risk_revenue = high_risk_orders['Order_Value'].sum()
    in_production_at_risk = high_risk_orders[high_risk_orders['Queue_Position'] == 0]['Order_Value'].sum()
    in_queue_at_risk = high_risk_orders[high_risk_orders['Queue_Position'] > 0]['Order_Value'].sum()

    over_limit_count = len(high_risk_orders[high_risk_orders['Risk_Category'] == 'Over Limit'])
    near_limit_count = len(high_risk_orders[high_risk_orders['Risk_Category'] == 'Near Limit'])

    logger.info(f"High-risk orders identified: {len(high_risk_orders)}")
    logger.info(f"  - Over Limit customers: {over_limit_count} orders")
    logger.info(f"  - Near Limit customers: {near_limit_count} orders")
    logger.info(f"Total revenue at risk: R {total_at_risk_revenue:,.2f}")
    logger.info(f"  - Currently in production: R {in_production_at_risk:,.2f}")
    logger.info(f"  - In queue: R {in_queue_at_risk:,.2f}")

    # Sort by urgency (in production + over limit first)
    high_risk_orders['Urgency_Score'] = (
        (high_risk_orders['Risk_Category'] == 'Over Limit').astype(int) * 10 +
        (high_risk_orders['Queue_Position'] == 0).astype(int) * 5 +
        high_risk_orders['Order_Value'] / 1000
    )
    high_risk_orders = high_risk_orders.sort_values('Urgency_Score', ascending=False)

    return {
        'high_risk_orders': high_risk_orders,
        'total_at_risk_revenue': total_at_risk_revenue,
        'in_production_at_risk': in_production_at_risk,
        'in_queue_at_risk': in_queue_at_risk,
        'over_limit_count': over_limit_count,
        'near_limit_count': near_limit_count
    }


# ============================================================================
# ANALYSIS #2: Cash Flow Forecasting
# ============================================================================

def analyze_cash_flow_forecast(merged_df, forecast_days=60):
    """
    Project cash receipts based on production completion + payment history.

    Forecast Logic:
    - Production End Date → Invoice Date
    - Invoice Date + Payment Terms + Avg Days to Pay → Expected Payment Date
    - Risk-adjust based on customer payment reliability

    Args:
        merged_df: Unified cross-domain dataset
        forecast_days: Number of days to forecast (default 60)

    Returns:
        dict: Analysis results with daily/weekly forecasts
    """
    logger.info("=" * 80)
    logger.info("ANALYSIS #2: Cash Flow Forecasting")
    logger.info("=" * 80)

    # Filter for active orders
    active_orders = merged_df[merged_df['Status'] < 20].copy()

    # Filter for orders completing within forecast window
    forecast_end_date = CURRENT_DATE + timedelta(days=forecast_days)
    forecast_orders = active_orders[
        (active_orders['Expected_Payment_Date'] >= CURRENT_DATE) &
        (active_orders['Expected_Payment_Date'] <= forecast_end_date)
    ].copy()

    # Risk-adjust payment amounts based on credit category
    risk_adjustment_factors = {
        'Within Limit': 0.95,  # 95% confidence
        'Near Limit': 0.85,    # 85% confidence
        'Over Limit': 0.50,    # 50% confidence
        'No Credit Limit': 0.80  # 80% confidence
    }

    forecast_orders['Risk_Adjustment_Factor'] = forecast_orders['Risk_Category'].map(risk_adjustment_factors).fillna(0.80)
    forecast_orders['Expected_Receipt_Amount'] = forecast_orders['Order_Value'] * forecast_orders['Risk_Adjustment_Factor']
    forecast_orders['At_Risk_Amount'] = forecast_orders['Order_Value'] - forecast_orders['Expected_Receipt_Amount']

    # Create daily forecast
    date_range = pd.date_range(start=CURRENT_DATE, end=forecast_end_date, freq='D')
    daily_forecast = pd.DataFrame({'Date': date_range})

    # Aggregate expected receipts by date
    daily_receipts = forecast_orders.groupby('Expected_Payment_Date').agg({
        'Order_Value': 'sum',
        'Expected_Receipt_Amount': 'sum',
        'At_Risk_Amount': 'sum',
        'Order_ID': 'count'
    }).reset_index()
    daily_receipts.columns = ['Date', 'Gross_Revenue', 'Expected_Collection', 'At_Risk_Collection', 'Order_Count']

    # Merge with full date range
    daily_forecast = daily_forecast.merge(daily_receipts, on='Date', how='left').fillna(0)

    # Calculate cumulative
    daily_forecast['Cumulative_Expected'] = daily_forecast['Expected_Collection'].cumsum()
    daily_forecast['Cumulative_At_Risk'] = daily_forecast['At_Risk_Collection'].cumsum()

    # Weekly rollup
    forecast_orders['Week_Start'] = forecast_orders['Expected_Payment_Date'] - pd.to_timedelta(
        forecast_orders['Expected_Payment_Date'].dt.dayofweek, unit='D'
    )
    weekly_forecast = forecast_orders.groupby('Week_Start').agg({
        'Order_Value': 'sum',
        'Expected_Receipt_Amount': 'sum',
        'At_Risk_Amount': 'sum',
        'Order_ID': 'count'
    }).reset_index()
    weekly_forecast.columns = ['Week_Start', 'Gross_Revenue', 'Expected_Collection', 'At_Risk_Collection', 'Order_Count']

    # Add week numbers for visualization
    weekly_forecast['Week_Number'] = range(1, len(weekly_forecast) + 1)

    logger.info(f"Forecast period: {CURRENT_DATE.date()} to {forecast_end_date.date()}")
    logger.info(f"Orders in forecast window: {len(forecast_orders)}")
    logger.info(f"Total gross revenue: R {forecast_orders['Order_Value'].sum():,.2f}")
    logger.info(f"Expected collections (risk-adjusted): R {forecast_orders['Expected_Receipt_Amount'].sum():,.2f}")
    logger.info(f"At-risk collections: R {forecast_orders['At_Risk_Amount'].sum():,.2f}")

    # Calculate cash flow gap (delayed payments)
    avg_delay_days = forecast_orders['Avg_Days_Pay'].mean()
    delayed_cash_flow = forecast_orders['Order_Value'].sum() * (avg_delay_days / 30) * 0.1  # Simple estimate

    # Calculate daily average
    total_expected = forecast_orders['Expected_Receipt_Amount'].sum()
    daily_average = total_expected / forecast_days if forecast_days > 0 else 0

    logger.info(f"Average payment delay: {avg_delay_days:.0f} days")
    logger.info(f"Estimated working capital impact: R {delayed_cash_flow:,.2f}")
    logger.info(f"Daily average collection: R {daily_average:,.2f}")

    return {
        'forecast_orders': forecast_orders,
        'daily_forecast': daily_forecast,
        'weekly_forecast': weekly_forecast,
        'total_gross_revenue': forecast_orders['Order_Value'].sum(),
        'total_expected_collection': forecast_orders['Expected_Receipt_Amount'].sum(),
        'total_at_risk_collection': forecast_orders['At_Risk_Amount'].sum(),
        'daily_average': daily_average,
        'avg_delay_days': avg_delay_days,
        'working_capital_impact': delayed_cash_flow
    }


# ============================================================================
# ANALYSIS #3: Customer Delivery Risk Score
# ============================================================================

def analyze_delivery_risk_score(merged_df):
    """
    Calculate composite risk score for order delivery and payment.

    Risk Factors:
    - Queue Position (higher = more risk of delay)
    - Line Utilization (overloaded lines = delivery risk)
    - Credit Risk Category
    - Days Until Expected Payment

    Args:
        merged_df: Unified cross-domain dataset

    Returns:
        dict: Analysis results with risk scores per order
    """
    logger.info("=" * 80)
    logger.info("ANALYSIS #3: Customer Delivery Risk Score")
    logger.info("=" * 80)

    # Filter active orders
    active_orders = merged_df[merged_df['Status'] < 20].copy()

    # Calculate line utilization scores (from production scheduling)
    line_workload = active_orders.groupby('Floor').agg({
        'Production_Days': 'sum',
        'Order_ID': 'count'
    }).reset_index()
    line_workload.columns = ['Floor', 'Total_Days_Backlog', 'Order_Count']
    line_workload['Utilization_Score'] = line_workload['Total_Days_Backlog'] / line_workload['Total_Days_Backlog'].max()

    # Merge utilization back to orders
    active_orders = active_orders.merge(
        line_workload[['Floor', 'Utilization_Score', 'Total_Days_Backlog']],
        on='Floor',
        how='left'
    )

    # Risk scoring components (0-1 scale, normalized)

    # Component 1: Queue Position Risk (higher position = higher risk)
    max_queue_pos = active_orders['Queue_Position'].max()
    active_orders['Queue_Risk'] = active_orders['Queue_Position'] / max_queue_pos if max_queue_pos > 0 else 0

    # Component 2: Line Utilization Risk (already 0-1)
    active_orders['Line_Risk'] = active_orders['Utilization_Score'].fillna(0)

    # Component 3: Credit Risk (categorical to numeric)
    credit_risk_scores = {
        'Within Limit': 0.1,
        'Near Limit': 0.5,
        'Over Limit': 1.0,
        'No Credit Limit': 0.7
    }
    active_orders['Credit_Risk'] = active_orders['Risk_Category'].map(credit_risk_scores).fillna(0.5)

    # Component 4: Timeline Risk (orders far in future = higher uncertainty)
    max_days = active_orders['Days_Until_Production_Complete'].max()
    active_orders['Timeline_Risk'] = (active_orders['Days_Until_Production_Complete'] / max_days).fillna(0)

    # Composite Risk Score (weighted average)
    active_orders['Delivery_Risk_Score'] = (
        active_orders['Queue_Risk'] * 0.25 +
        active_orders['Line_Risk'] * 0.35 +
        active_orders['Credit_Risk'] * 0.30 +
        active_orders['Timeline_Risk'] * 0.10
    )

    # Risk categories
    active_orders['Risk_Level'] = pd.cut(
        active_orders['Delivery_Risk_Score'],
        bins=[0, 0.3, 0.6, 1.0],
        labels=['Low Risk', 'Medium Risk', 'High Risk'],
        include_lowest=True
    )

    # Sort by risk score
    active_orders = active_orders.sort_values('Delivery_Risk_Score', ascending=False)

    # Calculate summary statistics
    high_risk_count = len(active_orders[active_orders['Risk_Level'] == 'High Risk'])
    medium_risk_count = len(active_orders[active_orders['Risk_Level'] == 'Medium Risk'])
    low_risk_count = len(active_orders[active_orders['Risk_Level'] == 'Low Risk'])

    high_risk_revenue = active_orders[active_orders['Risk_Level'] == 'High Risk']['Order_Value'].sum()
    medium_risk_revenue = active_orders[active_orders['Risk_Level'] == 'Medium Risk']['Order_Value'].sum()

    logger.info(f"Risk distribution:")
    logger.info(f"  High Risk: {high_risk_count} orders (R {high_risk_revenue:,.2f})")
    logger.info(f"  Medium Risk: {medium_risk_count} orders (R {medium_risk_revenue:,.2f})")
    logger.info(f"  Low Risk: {low_risk_count} orders")

    # Calculate average risk score
    avg_risk_score = active_orders['Delivery_Risk_Score'].mean()
    logger.info(f"Average risk score: {avg_risk_score:.2f}")

    # Get top 100 risks for detailed analysis
    top_risks = active_orders.head(100)

    return {
        'risk_scored_orders': active_orders,
        'top_risks': top_risks,
        'high_risk_count': high_risk_count,
        'medium_risk_count': medium_risk_count,
        'low_risk_count': low_risk_count,
        'high_risk_revenue': high_risk_revenue,
        'medium_risk_revenue': medium_risk_revenue,
        'avg_risk_score': avg_risk_score
    }


# ============================================================================
# ANALYSIS #4: Revenue at Risk Analysis
# ============================================================================

def analyze_revenue_at_risk(merged_df):
    """
    Layer multiple risk dimensions to quantify total revenue at risk.

    Risk Layers:
    1. Production Delay Risk (orders in overloaded queues >90 days)
    2. Credit Risk (Over/Near Limit customers)
    3. High-Value Order Risk (orders >90th percentile)

    Args:
        merged_df: Unified cross-domain dataset

    Returns:
        dict: Analysis results with layered risk breakdown
    """
    logger.info("=" * 80)
    logger.info("ANALYSIS #4: Revenue at Risk Analysis")
    logger.info("=" * 80)

    # Filter active orders
    active_orders = merged_df[merged_df['Status'] < 20].copy()

    # Risk Layer 1: Production Delay Risk
    delay_threshold = 90
    active_orders['Delay_Risk'] = active_orders['Days_Until_Production_Complete'] > delay_threshold
    delay_risk_orders = active_orders[active_orders['Delay_Risk']]
    delay_risk_revenue = delay_risk_orders['Order_Value'].sum()

    # Risk Layer 2: Credit Risk
    high_credit_risk = ['Over Limit', 'Near Limit']
    active_orders['Credit_Risk_Flag'] = active_orders['Risk_Category'].isin(high_credit_risk)
    credit_risk_orders = active_orders[active_orders['Credit_Risk_Flag']]
    credit_risk_revenue = credit_risk_orders['Order_Value'].sum()

    # Risk Layer 3: High-Value Order Risk (concentration risk)
    value_threshold = active_orders['Order_Value'].quantile(0.90)
    active_orders['High_Value_Risk'] = active_orders['Order_Value'] >= value_threshold
    high_value_orders = active_orders[active_orders['High_Value_Risk']]
    high_value_revenue = high_value_orders['Order_Value'].sum()

    # Combined Risk (orders with multiple risk factors)
    active_orders['Risk_Factor_Count'] = (
        active_orders['Delay_Risk'].astype(int) +
        active_orders['Credit_Risk_Flag'].astype(int) +
        active_orders['High_Value_Risk'].astype(int)
    )

    # Critical risk: 2+ risk factors
    critical_risk_orders = active_orders[active_orders['Risk_Factor_Count'] >= 2]
    critical_risk_revenue = critical_risk_orders['Order_Value'].sum()

    # Total unique revenue at risk (any risk factor)
    any_risk_orders = active_orders[active_orders['Risk_Factor_Count'] > 0]
    total_at_risk_revenue = any_risk_orders['Order_Value'].sum()

    # Calculate percentages
    total_active_revenue = active_orders['Order_Value'].sum()
    at_risk_pct = (total_at_risk_revenue / total_active_revenue * 100) if total_active_revenue > 0 else 0
    critical_pct = (critical_risk_revenue / total_active_revenue * 100) if total_active_revenue > 0 else 0

    logger.info(f"Total active order revenue: R {total_active_revenue:,.2f}")
    logger.info(f"")
    logger.info(f"Risk Layer Breakdown:")
    logger.info(f"  Layer 1 - Production Delay (>{delay_threshold} days): {len(delay_risk_orders)} orders, R {delay_risk_revenue:,.2f}")
    logger.info(f"  Layer 2 - Credit Risk: {len(credit_risk_orders)} orders, R {credit_risk_revenue:,.2f}")
    logger.info(f"  Layer 3 - High Value Risk: {len(high_value_orders)} orders, R {high_value_revenue:,.2f}")
    logger.info(f"")
    logger.info(f"Combined Risk Analysis:")
    logger.info(f"  Orders with ANY risk factor: {len(any_risk_orders)} ({at_risk_pct:.1f}% of revenue)")
    logger.info(f"  CRITICAL (2+ risk factors): {len(critical_risk_orders)} ({critical_pct:.1f}% of revenue)")
    logger.info(f"  Total revenue at risk: R {total_at_risk_revenue:,.2f}")
    logger.info(f"  Critical revenue at risk: R {critical_risk_revenue:,.2f}")

    # Mitigation recommendations by risk type
    active_orders['Mitigation_Strategy'] = active_orders.apply(
        lambda row: _recommend_mitigation_strategy(row), axis=1
    )

    # Ensure mitigation strategy is in the filtered dataframes
    any_risk_orders = active_orders[active_orders['Risk_Factor_Count'] > 0].copy()
    critical_risk_orders = active_orders[active_orders['Risk_Factor_Count'] >= 2].copy()

    return {
        'at_risk_orders': any_risk_orders,
        'critical_orders': critical_risk_orders,  # Alias for PDF compatibility
        'critical_risk_orders': critical_risk_orders,
        'total_active_revenue': total_active_revenue,
        'total_at_risk_revenue': total_at_risk_revenue,
        'critical_revenue': critical_risk_revenue,  # Alias for PDF compatibility
        'critical_risk_revenue': critical_risk_revenue,
        'at_risk_pct': at_risk_pct,
        'critical_pct': critical_pct,
        'critical_order_count': len(critical_risk_orders),  # Add count for PDF
        'delay_risk_revenue': delay_risk_revenue,
        'credit_risk_revenue': credit_risk_revenue,
        'high_value_revenue': high_value_revenue,
        'delay_risk_count': len(delay_risk_orders),
        'credit_risk_count': len(credit_risk_orders),
        'high_value_count': len(high_value_orders)
    }


def _recommend_mitigation_strategy(row):
    """Helper function to recommend mitigation strategies based on risk profile."""
    strategies = []

    if row['Delay_Risk']:
        strategies.append("Expedite production or notify customer of delay")
    if row['Credit_Risk_Flag']:
        strategies.append("Require prepayment or hold production")
    if row['High_Value_Risk']:
        strategies.append("Executive escalation for high-value order")

    if not strategies:
        return "No mitigation needed"

    return " | ".join(strategies)


# ============================================================================
# ANALYSIS #5: Customer Lifetime Value vs Production Allocation
# ============================================================================

def analyze_ltv_vs_allocation(merged_df, ltv_df):
    """
    Compare customer LTV with production queue allocation to identify optimization opportunities.

    Key Insights:
    - High-LTV customers stuck in long queues (prioritize)
    - Low-LTV customers receiving preferential allocation (deprioritize)
    - LTV-weighted queue optimization recommendations

    Args:
        merged_df: Unified cross-domain dataset
        ltv_df: Customer LTV calculations

    Returns:
        dict: Analysis results with optimization recommendations
    """
    logger.info("=" * 80)
    logger.info("ANALYSIS #5: Customer Lifetime Value vs Production Allocation")
    logger.info("=" * 80)

    if ltv_df.empty:
        logger.warning("No LTV data available - skipping analysis")
        return {}

    # Filter active orders
    active_orders = merged_df[merged_df['Status'] < 20].copy()

    # Merge with LTV data
    active_orders = active_orders.merge(
        ltv_df[['Account_Number', 'Total_Revenue', 'Order_Count', 'LTV_Score', 'LTV_Tier']],
        left_on='Debtor',
        right_on='Account_Number',
        how='left'
    )

    # Calculate optimization opportunity score
    # High opportunity = High LTV + High Queue Position (should be prioritized)
    max_queue = active_orders['Queue_Position'].max()
    active_orders['Queue_Position_Normalized'] = active_orders['Queue_Position'] / max_queue if max_queue > 0 else 0

    active_orders['Optimization_Opportunity'] = (
        active_orders['LTV_Score'].fillna(0) *
        active_orders['Queue_Position_Normalized']
    )

    # Identify top optimization opportunities
    active_orders = active_orders.sort_values('Optimization_Opportunity', ascending=False)

    # Segment analysis
    tier1_orders = active_orders[active_orders['LTV_Tier'] == 'Tier 1 (High)']
    tier1_avg_queue = tier1_orders['Queue_Position'].mean()
    tier1_avg_wait = tier1_orders['Days_Until_Production_Complete'].mean()

    tier3_orders = active_orders[active_orders['LTV_Tier'] == 'Tier 3 (Low)']
    tier3_avg_queue = tier3_orders['Queue_Position'].mean()
    tier3_avg_wait = tier3_orders['Days_Until_Production_Complete'].mean()

    # Calculate potential revenue impact of re-prioritization
    # Assume 10% revenue uplift from improved service to Tier 1 customers
    tier1_revenue_potential = tier1_orders['Order_Value'].sum() * 0.10

    logger.info(f"LTV-based queue analysis:")
    logger.info(f"  Tier 1 (High LTV) customers:")
    logger.info(f"    - {len(tier1_orders)} orders")
    logger.info(f"    - Avg queue position: {tier1_avg_queue:.1f}")
    logger.info(f"    - Avg wait time: {tier1_avg_wait:.0f} days")
    logger.info(f"  Tier 3 (Low LTV) customers:")
    logger.info(f"    - {len(tier3_orders)} orders")
    logger.info(f"    - Avg queue position: {tier3_avg_queue:.1f}")
    logger.info(f"    - Avg wait time: {tier3_avg_wait:.0f} days")
    logger.info(f"")
    logger.info(f"Potential revenue uplift from re-prioritization: R {tier1_revenue_potential:,.2f}")

    # Identify specific orders to expedite
    expedite_candidates = active_orders[
        (active_orders['LTV_Tier'] == 'Tier 1 (High)') &
        (active_orders['Queue_Position'] > 5) &
        (active_orders['Risk_Category'] == 'Within Limit')
    ].head(20)

    logger.info(f"")
    logger.info(f"Top {len(expedite_candidates)} orders recommended for expediting:")
    logger.info(f"  (High LTV customers currently in deep queue)")

    return {
        'ltv_analyzed_orders': active_orders,
        'tier1_orders': tier1_orders,
        'tier3_orders': tier3_orders,
        'tier1_avg_queue': tier1_avg_queue,
        'tier1_avg_wait': tier1_avg_wait,
        'tier3_avg_queue': tier3_avg_queue,
        'tier3_avg_wait': tier3_avg_wait,
        'revenue_potential': tier1_revenue_potential,
        'expedite_candidates': expedite_candidates
    }


# ============================================================================
# ANALYSIS #6: Payment Performance by Production Line/Product
# ============================================================================

def analyze_payment_by_floor(merged_df):
    """
    Correlate production lines with customer payment performance.

    Insights:
    - Which floors serve customers with better payment history
    - Product line profitability adjusted for payment risk
    - Capacity reallocation recommendations

    Args:
        merged_df: Unified cross-domain dataset

    Returns:
        dict: Analysis results with floor-level payment metrics
    """
    logger.info("=" * 80)
    logger.info("ANALYSIS #6: Payment Performance by Production Line/Product")
    logger.info("=" * 80)

    # Aggregate by floor
    floor_analysis = merged_df.groupby('Floor').agg({
        'Order_ID': 'count',
        'Order_Value': 'sum',
        'Avg_Days_Pay': 'mean',
        'Credit_Used_Pct': 'mean',
        'Balance': 'sum'
    }).reset_index()

    floor_analysis.columns = [
        'Floor', 'Order_Count', 'Total_Revenue',
        'Avg_Payment_Days', 'Avg_Credit_Utilization', 'Total_Customer_Balance'
    ]

    # Calculate risk-adjusted revenue (penalize slow payers)
    baseline_payment_days = 30
    floor_analysis['Payment_Delay_Factor'] = floor_analysis['Avg_Payment_Days'] / baseline_payment_days
    floor_analysis['Risk_Adjusted_Revenue'] = floor_analysis['Total_Revenue'] / floor_analysis['Payment_Delay_Factor']

    # Sort by risk-adjusted revenue
    floor_analysis = floor_analysis.sort_values('Risk_Adjusted_Revenue', ascending=False)

    # Calculate efficiency score (revenue per order, adjusted for payment risk)
    floor_analysis['Revenue_Per_Order'] = floor_analysis['Total_Revenue'] / floor_analysis['Order_Count']
    floor_analysis['Efficiency_Score'] = floor_analysis['Risk_Adjusted_Revenue'] / floor_analysis['Order_Count']

    logger.info(f"Production line payment performance:")
    for _, row in floor_analysis.iterrows():
        logger.info(f"  {row['Floor']}:")
        logger.info(f"    Revenue: R {row['Total_Revenue']:,.2f}")
        logger.info(f"    Avg payment delay: {row['Avg_Payment_Days']:.0f} days")
        logger.info(f"    Risk-adjusted revenue: R {row['Risk_Adjusted_Revenue']:,.2f}")
        logger.info(f"    Efficiency score: {row['Efficiency_Score']:,.0f}")
        logger.info("")

    # Identify best and worst performing lines
    best_floor = floor_analysis.iloc[0]['Floor']
    best_avg_days = floor_analysis.iloc[0]['Avg_Payment_Days']
    worst_floor = floor_analysis.iloc[-1]['Floor']
    worst_avg_days = floor_analysis.iloc[-1]['Avg_Payment_Days']

    logger.info(f"Best performing line: {best_floor} (fastest payments, highest risk-adjusted revenue)")
    logger.info(f"Worst performing line: {worst_floor} (slowest payments, lowest risk-adjusted revenue)")

    return {
        'floor_analysis': floor_analysis,
        'best_floor': best_floor,
        'best_avg_days': best_avg_days,
        'worst_floor': worst_floor,
        'worst_avg_days': worst_avg_days
    }


# ============================================================================
# CSV Output Functions
# ============================================================================

def save_analysis_outputs(results):
    """
    Save all analysis results to CSV files.

    Args:
        results: Dictionary containing all analysis results
    """
    logger.info("=" * 80)
    logger.info("Saving analysis outputs to CSV...")
    logger.info("=" * 80)

    output_files = []

    # Analysis #1: High-risk orders
    if 'creditworthiness' in results and not results['creditworthiness']['high_risk_orders'].empty:
        filepath = OUTPUT_DIR / "cross_domain_high_risk_orders.csv"
        df = results['creditworthiness']['high_risk_orders'][[
            'Order_ID', 'Order_Number', 'Debtor', 'Name', 'Risk_Category',
            'Queue_Position', 'Order_Value', 'Balance', 'Credit_Limit',
            'Start_Date', 'End_Date', 'Recommended_Action', 'Urgency_Score'
        ]]
        df.to_csv(filepath, index=False)
        output_files.append(filepath)
        logger.info(f"✓ Saved: {filepath.name}")

    # Analysis #2: Cash flow forecast
    if 'cash_flow' in results:
        # Daily forecast
        filepath = OUTPUT_DIR / "cross_domain_cash_flow_daily.csv"
        results['cash_flow']['daily_forecast'].to_csv(filepath, index=False)
        output_files.append(filepath)
        logger.info(f"✓ Saved: {filepath.name}")

        # Weekly forecast
        filepath = OUTPUT_DIR / "cross_domain_cash_flow_weekly.csv"
        results['cash_flow']['weekly_forecast'].to_csv(filepath, index=False)
        output_files.append(filepath)
        logger.info(f"✓ Saved: {filepath.name}")

    # Analysis #3: Delivery risk scores
    if 'delivery_risk' in results and not results['delivery_risk']['risk_scored_orders'].empty:
        filepath = OUTPUT_DIR / "cross_domain_delivery_risk_scores.csv"
        df = results['delivery_risk']['risk_scored_orders'][[
            'Order_ID', 'Order_Number', 'Debtor', 'Name', 'Floor',
            'Queue_Position', 'Order_Value', 'Risk_Level', 'Delivery_Risk_Score',
            'Queue_Risk', 'Line_Risk', 'Credit_Risk', 'Timeline_Risk',
            'Days_Until_Production_Complete'
        ]].head(100)  # Top 100 riskiest orders
        df.to_csv(filepath, index=False)
        output_files.append(filepath)
        logger.info(f"✓ Saved: {filepath.name}")

    # Analysis #4: Revenue at risk
    if 'revenue_risk' in results and not results['revenue_risk']['critical_risk_orders'].empty:
        filepath = OUTPUT_DIR / "cross_domain_revenue_at_risk.csv"
        df = results['revenue_risk']['critical_risk_orders'][[
            'Order_ID', 'Order_Number', 'Debtor', 'Name', 'Order_Value',
            'Risk_Factor_Count', 'Delay_Risk', 'Credit_Risk_Flag', 'High_Value_Risk',
            'Mitigation_Strategy', 'Days_Until_Production_Complete'
        ]]
        df.to_csv(filepath, index=False)
        output_files.append(filepath)
        logger.info(f"✓ Saved: {filepath.name}")

    # Analysis #5: LTV analysis
    if 'ltv_allocation' in results and 'expedite_candidates' in results['ltv_allocation']:
        if not results['ltv_allocation']['expedite_candidates'].empty:
            filepath = OUTPUT_DIR / "cross_domain_ltv_optimization.csv"
            df = results['ltv_allocation']['expedite_candidates'][[
                'Order_ID', 'Order_Number', 'Debtor', 'Name', 'LTV_Tier',
                'LTV_Score', 'Queue_Position', 'Order_Value', 'Days_Until_Production_Complete',
                'Optimization_Opportunity'
            ]]
            df.to_csv(filepath, index=False)
            output_files.append(filepath)
            logger.info(f"✓ Saved: {filepath.name}")

    # Analysis #6: Floor payment performance
    if 'floor_payment' in results and not results['floor_payment']['floor_analysis'].empty:
        filepath = OUTPUT_DIR / "cross_domain_floor_payment_performance.csv"
        results['floor_payment']['floor_analysis'].to_csv(filepath, index=False)
        output_files.append(filepath)
        logger.info(f"✓ Saved: {filepath.name}")

    # Summary file
    summary_data = {
        'Analysis': [
            'Creditworthiness vs Priority',
            'Cash Flow Forecast',
            'Delivery Risk Score',
            'Revenue at Risk',
            'LTV vs Allocation',
            'Floor Payment Performance'
        ],
        'Key_Metric': [
            f"R {results.get('creditworthiness', {}).get('total_at_risk_revenue', 0):,.2f} at risk",
            f"R {results.get('cash_flow', {}).get('total_expected_collection', 0):,.2f} expected in 60 days",
            f"{results.get('delivery_risk', {}).get('high_risk_count', 0)} high-risk orders",
            f"{results.get('revenue_risk', {}).get('at_risk_pct', 0):.1f}% revenue at risk",
            f"R {results.get('ltv_allocation', {}).get('revenue_potential', 0):,.2f} potential uplift",
            f"{results.get('floor_payment', {}).get('best_floor', 'N/A')} best performing line"
        ]
    }

    summary_df = pd.DataFrame(summary_data)
    filepath = OUTPUT_DIR / "cross_domain_summary.csv"
    summary_df.to_csv(filepath, index=False)
    output_files.append(filepath)
    logger.info(f"✓ Saved: {filepath.name}")

    logger.info(f"")
    logger.info(f"Total output files created: {len(output_files)}")

    return output_files


# ============================================================================
# Visualization Functions
# ============================================================================

def create_risk_heatmap(high_risk_orders):
    """
    Create a heatmap showing risk distribution by floor and credit category.

    Args:
        high_risk_orders (pd.DataFrame): High-risk orders from creditworthiness analysis

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating risk distribution heatmap...")

    # Create pivot table for heatmap
    pivot_data = high_risk_orders.groupby(['Floor', 'Risk_Category']).agg({
        'Order_Value': 'sum'
    }).reset_index()

    pivot = pivot_data.pivot(index='Floor', columns='Risk_Category', values='Order_Value')
    pivot = pivot.fillna(0) / 1000  # Convert to thousands

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))

    # Create heatmap
    sns.heatmap(pivot, annot=True, fmt='.0f', cmap='YlOrRd',
                cbar_kws={'label': 'Order Value (R thousands)'},
                linewidths=0.5, linecolor='gray', ax=ax)

    ax.set_title('Risk Distribution: Order Value by Floor and Credit Category',
                 fontsize=14, weight='bold', pad=20)
    ax.set_xlabel('Credit Risk Category', fontsize=11, weight='bold')
    ax.set_ylabel('Production Floor', fontsize=11, weight='bold')

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'risk_heatmap.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved risk heatmap to {chart_path}")

    return str(chart_path)


def create_cash_flow_waterfall(daily_forecast, weekly_forecast):
    """
    Create a waterfall chart showing expected cash flow over 60 days.

    Args:
        daily_forecast (pd.DataFrame): Daily cash flow forecast
        weekly_forecast (pd.DataFrame): Weekly cash flow forecast

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating cash flow waterfall chart...")

    # Use weekly data for cleaner visualization
    weeks = weekly_forecast['Week_Number'].tolist()
    amounts = weekly_forecast['Expected_Collection'].tolist()

    fig, ax = plt.subplots(figsize=(12, 6))

    # Calculate cumulative positions for waterfall
    cumulative = [0]
    for amount in amounts:
        cumulative.append(cumulative[-1] + amount)

    # Draw waterfall bars
    bar_width = 0.6
    x_positions = range(len(weeks))

    for i, (week, amount) in enumerate(zip(weeks, amounts)):
        # Color gradient from blue to green
        color_intensity = 0.3 + (0.7 * i / len(weeks))
        color = plt.cm.Blues(color_intensity)

        # Draw bar
        bar = ax.bar(i, amount, bar_width, bottom=cumulative[i],
                    color=color, alpha=0.9, edgecolor='darkblue', linewidth=1.5)

        # Add value label
        ax.text(i, cumulative[i] + amount/2, f'R {amount/1000:.0f}K',
                ha='center', va='center', fontsize=9, weight='bold', color='white')

        # Draw connecting line
        if i < len(weeks) - 1:
            ax.plot([i + bar_width/2, i + 1 - bar_width/2],
                   [cumulative[i+1], cumulative[i+1]],
                   'k--', linewidth=1, alpha=0.4)

    # Total line
    total = cumulative[-1]
    ax.axhline(y=total, color='#2c3e50', linestyle='-', linewidth=2, alpha=0.6)
    ax.text(len(weeks) - 0.5, total + total*0.03,
            f'Total: R {total/1e6:.2f}M',
            fontsize=12, weight='bold', color='#2c3e50')

    # Formatting
    ax.set_xticks(x_positions)
    ax.set_xticklabels([f'Week {w}' for w in weeks], fontsize=10, rotation=45, ha='right')
    ax.set_ylabel('Expected Collections (R)', fontsize=11, weight='bold')
    ax.set_title('60-Day Cash Flow Forecast (Risk-Adjusted)', fontsize=14, weight='bold', pad=20)

    # Format y-axis
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'R {x/1e6:.1f}M'))

    ax.grid(axis='y', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'cash_flow_waterfall.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved cash flow waterfall to {chart_path}")

    return str(chart_path)


def create_delivery_risk_scatter(top_risks):
    """
    Create a scatter plot showing delivery risk vs order value.

    Args:
        top_risks (pd.DataFrame): Top risk orders from delivery risk analysis

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating delivery risk scatter plot...")

    fig, ax = plt.subplots(figsize=(10, 7))

    # Color by risk level
    colors_map = {
        'High Risk': '#e74c3c',
        'Medium Risk': '#f39c12',
        'Low Risk': '#2ecc71'
    }

    for risk_level in ['Low Risk', 'Medium Risk', 'High Risk']:
        data = top_risks[top_risks['Risk_Level'] == risk_level]
        if len(data) > 0:
            ax.scatter(data['Delivery_Risk_Score'], data['Order_Value']/1000,
                      c=colors_map[risk_level], label=risk_level,
                      s=100, alpha=0.6, edgecolors='black', linewidth=0.5)

    ax.set_xlabel('Delivery Risk Score', fontsize=11, weight='bold')
    ax.set_ylabel('Order Value (R thousands)', fontsize=11, weight='bold')
    ax.set_title('Delivery Risk Analysis: Risk Score vs Order Value',
                 fontsize=14, weight='bold', pad=20)

    ax.legend(title='Risk Level', fontsize=10, title_fontsize=11)
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'delivery_risk_scatter.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved delivery risk scatter to {chart_path}")

    return str(chart_path)


def create_revenue_at_risk_chart(critical_orders):
    """
    Create a stacked bar chart showing revenue at risk by mitigation strategy.

    Args:
        critical_orders (pd.DataFrame): Critical orders from revenue at risk analysis

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating revenue at risk chart...")

    # Aggregate by mitigation strategy
    strategy_summary = critical_orders.groupby('Mitigation_Strategy').agg({
        'Order_Value': 'sum',
        'Order_ID': 'count'
    }).reset_index()

    strategy_summary.columns = ['Strategy', 'Total_Value', 'Order_Count']
    strategy_summary = strategy_summary.sort_values('Total_Value', ascending=False)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # Chart 1: Value by strategy
    colors = plt.cm.Reds(np.linspace(0.4, 0.9, len(strategy_summary)))
    bars1 = ax1.barh(range(len(strategy_summary)), strategy_summary['Total_Value']/1000,
                     color=colors, edgecolor='darkred', linewidth=1.5)

    ax1.set_yticks(range(len(strategy_summary)))
    ax1.set_yticklabels(strategy_summary['Strategy'], fontsize=9)
    ax1.set_xlabel('Total Order Value (R thousands)', fontsize=11, weight='bold')
    ax1.set_title('Revenue at Risk by Mitigation Strategy', fontsize=12, weight='bold', pad=15)
    ax1.invert_yaxis()

    # Add value labels
    for i, (bar, val) in enumerate(zip(bars1, strategy_summary['Total_Value'])):
        ax1.text(bar.get_width(), bar.get_y() + bar.get_height()/2,
                f' R{val/1000:.0f}K',
                ha='left', va='center', fontsize=9, weight='bold')

    # Chart 2: Order count by strategy
    bars2 = ax2.barh(range(len(strategy_summary)), strategy_summary['Order_Count'],
                     color=colors, edgecolor='darkred', linewidth=1.5)

    ax2.set_yticks(range(len(strategy_summary)))
    ax2.set_yticklabels([''] * len(strategy_summary))  # Hide labels on second chart
    ax2.set_xlabel('Number of Orders', fontsize=11, weight='bold')
    ax2.set_title('Order Count by Strategy', fontsize=12, weight='bold', pad=15)
    ax2.invert_yaxis()

    # Add count labels
    for i, (bar, count) in enumerate(zip(bars2, strategy_summary['Order_Count'])):
        ax2.text(bar.get_width(), bar.get_y() + bar.get_height()/2,
                f' {count}',
                ha='left', va='center', fontsize=9, weight='bold')

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'revenue_at_risk.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved revenue at risk chart to {chart_path}")

    return str(chart_path)


def create_floor_payment_performance_chart(floor_analysis):
    """
    Create a bar chart showing payment performance by production floor.

    Args:
        floor_analysis (pd.DataFrame): Floor payment analysis data

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating floor payment performance chart...")

    # Sort by average days to pay
    floor_data = floor_analysis.sort_values('Avg_Payment_Days')

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # Chart 1: Average days to pay
    colors1 = ['#2ecc71' if x < 30 else '#f39c12' if x < 45 else '#e74c3c'
               for x in floor_data['Avg_Payment_Days']]

    bars1 = ax1.bar(range(len(floor_data)), floor_data['Avg_Payment_Days'],
                    color=colors1, edgecolor='black', linewidth=1.5, alpha=0.8)

    ax1.set_xticks(range(len(floor_data)))
    ax1.set_xticklabels(floor_data['Floor'], fontsize=10)
    ax1.set_ylabel('Average Days to Pay', fontsize=11, weight='bold')
    ax1.set_title('Payment Speed by Production Floor', fontsize=12, weight='bold', pad=15)
    ax1.axhline(y=30, color='green', linestyle='--', linewidth=2, alpha=0.5, label='30-day target')
    ax1.legend()

    # Add value labels
    for bar, val in zip(bars1, floor_data['Avg_Payment_Days']):
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                f'{val:.0f}d',
                ha='center', va='bottom', fontsize=9, weight='bold')

    ax1.grid(axis='y', alpha=0.3, linestyle='--')
    ax1.set_axisbelow(True)

    # Chart 2: Total order value
    bars2 = ax2.bar(range(len(floor_data)), floor_data['Total_Revenue']/1000,
                    color='#3498db', edgecolor='black', linewidth=1.5, alpha=0.8)

    ax2.set_xticks(range(len(floor_data)))
    ax2.set_xticklabels(floor_data['Floor'], fontsize=10)
    ax2.set_ylabel('Total Order Value (R thousands)', fontsize=11, weight='bold')
    ax2.set_title('Order Value by Floor', fontsize=12, weight='bold', pad=15)

    # Add value labels
    for bar, val in zip(bars2, floor_data['Total_Revenue']):
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                f'R{val/1000:.0f}K',
                ha='center', va='bottom', fontsize=9, weight='bold')

    ax2.grid(axis='y', alpha=0.3, linestyle='--')
    ax2.set_axisbelow(True)

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'floor_payment_performance.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved floor payment performance chart to {chart_path}")

    return str(chart_path)


def create_executive_dashboard(results):
    """
    Create a comprehensive executive dashboard with key metrics.

    Args:
        results (dict): All analysis results

    Returns:
        str: Path to saved chart image
    """
    logger.info("Creating executive dashboard...")

    fig = plt.figure(figsize=(12, 8))
    gs = fig.add_gridspec(3, 3, hspace=0.4, wspace=0.3)

    # Extract key metrics
    high_risk_revenue = results.get('creditworthiness', {}).get('total_at_risk_revenue', 0)
    cash_flow_60d = results.get('cash_flow', {}).get('total_expected_collection', 0)
    high_risk_orders = results.get('delivery_risk', {}).get('high_risk_count', 0)
    revenue_at_risk_pct = results.get('revenue_risk', {}).get('at_risk_pct', 0)
    critical_orders = results.get('revenue_risk', {}).get('critical_order_count', 0)

    # Metric 1: High Risk Revenue
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.text(0.5, 0.6, f'R {high_risk_revenue/1e6:.2f}M',
             ha='center', va='center', fontsize=24, weight='bold', color='#e74c3c')
    ax1.text(0.5, 0.3, 'Revenue at Risk\n(Over/Near Limit)',
             ha='center', va='center', fontsize=11, color='#7f8c8d')
    ax1.axis('off')
    ax1.set_facecolor('#fff5f5')

    # Metric 2: Cash Flow Forecast
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.text(0.5, 0.6, f'R {cash_flow_60d/1e6:.2f}M',
             ha='center', va='center', fontsize=24, weight='bold', color='#3498db')
    ax2.text(0.5, 0.3, '60-Day Cash Flow\n(Risk-Adjusted)',
             ha='center', va='center', fontsize=11, color='#7f8c8d')
    ax2.axis('off')
    ax2.set_facecolor('#f0f8ff')

    # Metric 3: Revenue at Risk %
    ax3 = fig.add_subplot(gs[0, 2])
    ax3.text(0.5, 0.6, f'{revenue_at_risk_pct:.1f}%',
             ha='center', va='center', fontsize=24, weight='bold', color='#e67e22')
    ax3.text(0.5, 0.3, 'Active Revenue\nat Risk',
             ha='center', va='center', fontsize=11, color='#7f8c8d')
    ax3.axis('off')
    ax3.set_facecolor('#fff8f0')

    # Metric 4: High Risk Orders
    ax4 = fig.add_subplot(gs[1, 0])
    ax4.text(0.5, 0.6, f'{high_risk_orders}',
             ha='center', va='center', fontsize=24, weight='bold', color='#9b59b6')
    ax4.text(0.5, 0.3, 'High Risk\nDelivery Orders',
             ha='center', va='center', fontsize=11, color='#7f8c8d')
    ax4.axis('off')
    ax4.set_facecolor('#faf5ff')

    # Metric 5: Critical Orders
    ax5 = fig.add_subplot(gs[1, 1])
    ax5.text(0.5, 0.6, f'{critical_orders}',
             ha='center', va='center', fontsize=24, weight='bold', color='#c0392b')
    ax5.text(0.5, 0.3, 'Critical Orders\n(2+ Risk Factors)',
             ha='center', va='center', fontsize=11, color='#7f8c8d')
    ax5.axis('off')
    ax5.set_facecolor('#ffebee')

    # Chart 6: Risk Category Distribution (bottom row, spanning 3 columns)
    ax6 = fig.add_subplot(gs[2, :])

    if 'creditworthiness' in results and 'high_risk_orders' in results['creditworthiness']:
        high_risk_df = results['creditworthiness']['high_risk_orders']
        risk_dist = high_risk_df.groupby('Risk_Category')['Order_Value'].sum() / 1000

        colors_map = {
            'Over Limit': '#e74c3c',
            'Near Limit': '#f39c12',
            'Within Limit': '#2ecc71',
            'No Credit Limit': '#95a5a6'
        }

        colors = [colors_map.get(cat, '#3498db') for cat in risk_dist.index]

        bars = ax6.bar(range(len(risk_dist)), risk_dist.values, color=colors,
                      edgecolor='black', linewidth=1.5, alpha=0.8)

        ax6.set_xticks(range(len(risk_dist)))
        ax6.set_xticklabels(risk_dist.index, fontsize=10)
        ax6.set_ylabel('Order Value (R thousands)', fontsize=11, weight='bold')
        ax6.set_title('Revenue Distribution by Credit Risk Category',
                     fontsize=12, weight='bold', pad=10)

        # Add value labels
        for bar, val in zip(bars, risk_dist.values):
            ax6.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                    f'R{val:.0f}K',
                    ha='center', va='bottom', fontsize=9, weight='bold')

        ax6.grid(axis='y', alpha=0.3, linestyle='--')
        ax6.set_axisbelow(True)

    # Overall title
    fig.suptitle('Cross-Domain Analysis - Executive Dashboard',
                 fontsize=16, weight='bold', y=0.98)

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'executive_dashboard.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved executive dashboard to {chart_path}")

    return str(chart_path)


# ============================================================================
# PDF Report Generation
# ============================================================================

def generate_pdf_report(results):
    """
    Generate a comprehensive PDF report with all cross-domain analysis results.

    Args:
        results (dict): All analysis results from the 6 core analyses
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pdf_path = OUTPUT_DIR / f'cross_domain_analysis_report_{datetime.now().strftime("%Y%m%d")}.pdf'

    logger.info("")
    logger.info("=" * 80)
    logger.info(f"Generating PDF report: {pdf_path}")
    logger.info("=" * 80)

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

    # Define styles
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

    subheading_style = ParagraphStyle(
        'CustomSubHeading',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor('#7f8c8d'),
        spaceAfter=10,
        fontName='Helvetica-Bold'
    )

    normal_style = styles['Normal']

    # Title
    title = Paragraph("Cross-Domain Analysis Report", title_style)
    elements.append(title)

    subtitle = Paragraph("Customer Credit & Production Integration Analysis", subheading_style)
    elements.append(subtitle)

    date_text = Paragraph(
        f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        normal_style
    )
    elements.append(date_text)
    elements.append(Spacer(1, 0.3*inch))

    # Executive Summary
    elements.append(Paragraph("Executive Summary", heading_style))

    summary_data = [
        ['Analysis', 'Key Metric'],
        ['Creditworthiness vs Priority',
         f"R {results.get('creditworthiness', {}).get('total_at_risk_revenue', 0):,.0f} at risk"],
        ['Cash Flow Forecast (60 days)',
         f"R {results.get('cash_flow', {}).get('total_expected_collection', 0):,.0f} expected"],
        ['Delivery Risk Score',
         f"{results.get('delivery_risk', {}).get('high_risk_count', 0)} high-risk orders"],
        ['Revenue at Risk',
         f"{results.get('revenue_risk', {}).get('at_risk_pct', 0):.1f}% of active revenue"],
        ['Critical Orders',
         f"{results.get('revenue_risk', {}).get('critical_order_count', 0)} requiring immediate attention"],
        ['Best Performing Floor',
         f"{results.get('floor_payment', {}).get('best_floor', 'N/A')} "
         f"({results.get('floor_payment', {}).get('best_avg_days', 0):.0f} day avg payment)"]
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

    # Generate charts
    logger.info("Generating visualizations...")

    dashboard_path = create_executive_dashboard(results)

    # Add executive dashboard (keep title and dashboard together on same page)
    dashboard_section = []
    dashboard_section.append(Paragraph("Executive Dashboard", heading_style))
    dashboard_section.append(Spacer(1, 0.2*inch))
    if Path(dashboard_path).exists():
        img = Image(dashboard_path, width=6.5*inch, height=5.2*inch)
        dashboard_section.append(img)

    elements.append(KeepTogether(dashboard_section))
    elements.append(PageBreak())

    # Analysis 1: Creditworthiness vs Priority
    elements.append(Paragraph("Analysis 1: Customer Creditworthiness vs Production Priority", heading_style))

    if 'creditworthiness' in results and 'high_risk_orders' in results['creditworthiness']:
        high_risk_df = results['creditworthiness']['high_risk_orders']

        elements.append(Paragraph(
            f"<b>{len(high_risk_df)}</b> orders from Over-Limit or Near-Limit customers identified. "
            f"Total value at risk: <b>R {results['creditworthiness']['total_at_risk_revenue']:,.0f}</b>",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Create and add risk heatmap
        risk_heatmap_path = create_risk_heatmap(high_risk_df)
        if Path(risk_heatmap_path).exists():
            img = Image(risk_heatmap_path, width=6*inch, height=3.6*inch)
            elements.append(img)
            elements.append(Spacer(1, 0.2*inch))

        # Top risk orders table
        elements.append(Paragraph("Top 10 High-Risk Orders by Value", subheading_style))
        top_risk_orders = high_risk_df.nlargest(10, 'Order_Value')[[
            'Order_Number', 'Debtor', 'Risk_Category', 'Queue_Position', 'Order_Value'
        ]].copy()

        top_risk_orders['Order_Value'] = top_risk_orders['Order_Value'].apply(lambda x: f"R {x:,.0f}")

        table_data = [top_risk_orders.columns.tolist()] + top_risk_orders.values.tolist()
        risk_table = Table(table_data, colWidths=[1*inch, 1*inch, 1.3*inch, 1*inch, 1.2*inch])
        risk_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (3, 1), (4, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        elements.append(risk_table)

    elements.append(PageBreak())

    # Analysis 2: Cash Flow Forecast
    elements.append(Paragraph("Analysis 2: Cash Flow Forecasting (60 Days)", heading_style))

    if 'cash_flow' in results:
        elements.append(Paragraph(
            f"Expected collections over next 60 days: <b>R {results['cash_flow']['total_expected_collection']:,.0f}</b> "
            f"(risk-adjusted). Daily average: <b>R {results['cash_flow']['daily_average']:,.0f}</b>",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Add explanatory note
        elements.append(Paragraph(
            "<b>Understanding this analysis:</b> This forecast shows expected cash collections from orders completing "
            "in the next 60 days. The waterfall chart below displays weekly totals, where <b>Week 1</b> represents "
            "days 1-7 from today, <b>Week 2</b> represents days 8-14, and so on. Collection amounts are "
            "<i>risk-adjusted</i> based on each customer's historical payment behavior - customers with poor payment "
            "history have their expected collections reduced to reflect the likelihood of delayed payments. "
            "This provides a more realistic cash flow projection for working capital planning.",
            normal_style
        ))
        elements.append(Spacer(1, 0.15*inch))

        # Create and add cash flow waterfall
        cash_flow_path = create_cash_flow_waterfall(
            results['cash_flow']['daily_forecast'],
            results['cash_flow']['weekly_forecast']
        )
        if Path(cash_flow_path).exists():
            img = Image(cash_flow_path, width=6.5*inch, height=3.25*inch)
            elements.append(img)

    elements.append(PageBreak())

    # Analysis 3: Delivery Risk Score
    elements.append(Paragraph("Analysis 3: Customer Delivery Risk Score", heading_style))

    if 'delivery_risk' in results:
        elements.append(Paragraph(
            f"<b>{results['delivery_risk']['high_risk_count']}</b> orders classified as high delivery risk. "
            f"Average risk score: <b>{results['delivery_risk']['avg_risk_score']:.2f}</b>",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Add explanatory note
        elements.append(Paragraph(
            "<b>Understanding this analysis:</b> The Delivery Risk Score is a composite metric (0.0 to 1.0) that "
            "combines four key risk factors: <b>(1) Queue Position Risk</b> - how far back the order is in the "
            "production queue, <b>(2) Line Utilization Risk</b> - how overloaded the assigned production line is, "
            "<b>(3) Customer Credit Risk</b> - the customer's payment reliability and credit status, and "
            "<b>(4) Timeline Risk</b> - how close the order is to its due date. Orders are classified as "
            "<b>Low Risk</b> (score &lt; 0.3), <b>Medium Risk</b> (0.3 - 0.6), or <b>High Risk</b> (> 0.6). "
            "The scatter chart below shows the top 100 highest-risk orders, with larger order values indicating "
            "greater financial exposure if delivery fails or is delayed.",
            normal_style
        ))
        elements.append(Spacer(1, 0.15*inch))

        # Create and add delivery risk scatter
        delivery_risk_path = create_delivery_risk_scatter(results['delivery_risk']['top_risks'])
        if Path(delivery_risk_path).exists():
            img = Image(delivery_risk_path, width=6*inch, height=4.2*inch)
            elements.append(img)

    elements.append(PageBreak())

    # Analysis 4: Revenue at Risk
    elements.append(Paragraph("Analysis 4: Revenue at Risk Analysis", heading_style))

    if 'revenue_risk' in results:
        elements.append(Paragraph(
            f"<b>{results['revenue_risk']['at_risk_pct']:.1f}%</b> of active revenue is at risk. "
            f"<b>{results['revenue_risk']['critical_order_count']}</b> critical orders "
            f"(2+ risk factors) worth <b>R {results['revenue_risk']['critical_revenue']:,.0f}</b> "
            f"require immediate mitigation.",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Create and add revenue at risk chart
        if 'critical_orders' in results['revenue_risk'] and not results['revenue_risk']['critical_orders'].empty:
            revenue_risk_path = create_revenue_at_risk_chart(results['revenue_risk']['critical_orders'])
            if Path(revenue_risk_path).exists():
                img = Image(revenue_risk_path, width=6.5*inch, height=3*inch)
                elements.append(img)

    elements.append(PageBreak())

    # Analysis 6: Floor Payment Performance
    elements.append(Paragraph("Analysis 6: Payment Performance by Production Floor", heading_style))

    if 'floor_payment' in results and 'floor_analysis' in results['floor_payment']:
        floor_df = results['floor_payment']['floor_analysis']

        elements.append(Paragraph(
            f"Best performing floor: <b>{results['floor_payment']['best_floor']}</b> "
            f"with average payment time of <b>{results['floor_payment']['best_avg_days']:.0f} days</b>. "
            f"Worst: <b>{results['floor_payment']['worst_floor']}</b> "
            f"at <b>{results['floor_payment']['worst_avg_days']:.0f} days</b>.",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Create and add floor payment chart
        floor_payment_path = create_floor_payment_performance_chart(floor_df)
        if Path(floor_payment_path).exists():
            img = Image(floor_payment_path, width=6.5*inch, height=3*inch)
            elements.append(img)
            elements.append(Spacer(1, 0.2*inch))

        # Floor summary table
        elements.append(Paragraph("Floor Performance Summary", subheading_style))
        floor_table_data = floor_df[['Floor', 'Order_Count', 'Avg_Payment_Days', 'Total_Revenue']].copy()
        floor_table_data['Total_Revenue'] = floor_table_data['Total_Revenue'].apply(lambda x: f"R {x:,.0f}")
        floor_table_data['Avg_Payment_Days'] = floor_table_data['Avg_Payment_Days'].apply(lambda x: f"{x:.0f}")

        table_data = [floor_table_data.columns.tolist()] + floor_table_data.values.tolist()
        floor_table = Table(table_data, colWidths=[1*inch, 1.5*inch, 1.5*inch, 2*inch])
        floor_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 1), (3, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        elements.append(floor_table)

    # Build PDF
    logger.info("Building PDF document...")
    doc.build(elements)

    logger.info(f"✓ PDF report generated successfully: {pdf_path}")
    logger.info("")

    return str(pdf_path)


# ============================================================================
# Main Execution
# ============================================================================

def main():
    """
    Main execution function for cross-domain analysis.
    """
    logger.info("=" * 80)
    logger.info("CROSS-DOMAIN ANALYSIS")
    logger.info("Customer Credit + Production Scheduling Integration")
    logger.info("=" * 80)
    logger.info("")

    try:
        # Step 1: Load base data from Phase 1 and Phase 2
        logger.info("Step 1: Loading base data from Phase 1 and Phase 2...")
        logger.info("-" * 80)

        debtors_df = load_debtors_data()
        debtors_df = calculate_credit_utilization(debtors_df)
        debtors_df['Risk_Category'] = debtors_df.apply(classify_risk, axis=1)

        orders_df = load_orders_data()
        capacity_df = load_floor_capacity_data()

        prepared_orders = prepare_orders_for_scheduling(orders_df, capacity_df)
        schedule_df = calculate_production_schedule(prepared_orders, CURRENT_MONDAY)

        invoices_df = load_invoices_data()

        logger.info("")
        logger.info(f"✓ Loaded {len(debtors_df)} customer records")
        logger.info(f"✓ Loaded {len(orders_df)} orders")
        logger.info(f"✓ Generated schedule for {len(schedule_df)} order lines")
        logger.info(f"✓ Loaded {len(invoices_df)} invoice records")
        logger.info("")

        # Step 2: Merge cross-domain data
        logger.info("Step 2: Merging cross-domain data...")
        logger.info("-" * 80)
        merged_df = merge_cross_domain_data(orders_df, debtors_df, schedule_df)
        logger.info("")

        # Step 3: Calculate Customer LTV
        logger.info("Step 3: Calculating Customer Lifetime Value...")
        logger.info("-" * 80)
        ltv_df = calculate_customer_ltv(invoices_df)
        logger.info("")

        # Step 4: Run all 6 analyses
        results = {}

        results['creditworthiness'] = analyze_creditworthiness_vs_priority(merged_df)
        logger.info("")

        results['cash_flow'] = analyze_cash_flow_forecast(merged_df, forecast_days=60)
        logger.info("")

        results['delivery_risk'] = analyze_delivery_risk_score(merged_df)
        logger.info("")

        results['revenue_risk'] = analyze_revenue_at_risk(merged_df)
        logger.info("")

        results['ltv_allocation'] = analyze_ltv_vs_allocation(merged_df, ltv_df)
        logger.info("")

        results['floor_payment'] = analyze_payment_by_floor(merged_df)
        logger.info("")

        # Step 5: Save CSV outputs
        logger.info("")
        logger.info("Step 5: Saving CSV outputs...")
        logger.info("-" * 80)
        output_files = save_analysis_outputs(results)
        logger.info("")

        # Step 6: Generate PDF report
        logger.info("Step 6: Generating PDF report with visualizations...")
        logger.info("-" * 80)
        pdf_path = generate_pdf_report(results)

        # Final summary
        logger.info("")
        logger.info("=" * 80)
        logger.info("✓ Cross-Domain Analysis Complete!")
        logger.info("=" * 80)
        logger.info(f"CSV outputs saved to: {OUTPUT_DIR}")
        logger.info(f"PDF report saved to: {pdf_path}")
        logger.info("")
        logger.info("Key Findings:")
        logger.info(f"  • R {results.get('creditworthiness', {}).get('total_at_risk_revenue', 0):,.0f} in high-risk revenue")
        logger.info(f"  • {results.get('revenue_risk', {}).get('at_risk_pct', 0):.1f}% of active revenue at risk")
        logger.info(f"  • {results.get('revenue_risk', {}).get('critical_order_count', 0)} critical orders requiring immediate attention")
        logger.info(f"  • R {results.get('cash_flow', {}).get('total_expected_collection', 0):,.0f} expected in next 60 days")
        logger.info("")
        logger.info("Next steps:")
        logger.info("  1. Review PDF report for executive summary and visualizations")
        logger.info("  2. Review detailed CSV outputs for drill-down analysis")
        logger.info("  3. Integrate findings with Phase 3 delivery estimation")
        logger.info("  4. Implement recommended mitigation strategies")
        logger.info("")

        return results

    except Exception as e:
        logger.error(f"Error in cross-domain analysis: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
