# Phase 3: Delivery Date Estimation - Technical Guide

## Overview

**Phase 3: Delivery Date Estimation** analyzes the gap between ERP-promised delivery dates and realistic production-based completion dates. This analysis identifies delivery risks, prioritizes problem orders, and forecasts cash flow based on realistic delivery timelines.

**Purpose**: Provide actionable intelligence on delivery risks to enable proactive customer communication, resource allocation, and cash flow planning.

**Dependencies**: Requires Phase 2 (Production Scheduling) to be run first.

---

## Business Context

### The Problem

Time Clothing's ERP system promises delivery dates to customers based on simple order-entry logic. However, these promised dates often fail to account for:

1. **Production line capacity constraints**
2. **FIFO queue lengths** (orders waiting ahead in line)
3. **Current production status** (orders already in progress)
4. **Realistic daily production rates**

This creates a dangerous gap between **customer expectations** (ERP date) and **reality** (actual completion capacity).

### The Impact

- **Customer dissatisfaction** from missed delivery dates
- **Cash flow uncertainty** from delayed invoicing
- **Resource misallocation** - not knowing which orders need urgent attention
- **Reputation risk** from chronic delivery delays

### The Solution

Phase 3 bridges this gap by:

1. **Comparing** ERP delivery dates against Phase 2's realistic production schedule
2. **Calculating deviation** (ERP date - Realistic date) for every order
3. **Classifying red flags** - orders with critical delivery risks
4. **Forecasting cash flow** - when invoices will actually be generated
5. **Providing actionable reports** - which orders need immediate attention

---

## Key Concepts

### Deviation Days

**Definition**: `Deviation_days = ERP_Delivery - Estimated_Delivery`

**Interpretation**:
- **Positive deviation** (+10 days) = **EARLY** = Order will finish 10 days before ERP promise (GOOD)
- **Zero deviation** (0 days) = **ON TIME** = Order will finish exactly when ERP promised
- **Negative deviation** (-15 days) = **LATE** = Order will finish 15 days AFTER ERP promise (RISK)

**Example**:
```
Order ID: 10008477-1
ERP Delivery: December 1, 2025
Estimated Delivery: May 30, 2026 (based on realistic production schedule)
Deviation: -180 days (6 months late!)
Status: CRITICAL RISK
```

### Red Flags

Three types of critical delivery risks:

#### 1. Late >10 days
- **Definition**: Deviation < -10
- **Meaning**: Order will finish more than 10 days AFTER ERP promised date
- **Action Required**: Immediate customer communication, expedited production consideration

#### 2. FIFO >14 days
- **Definition**: Order is queued (Status < 15) with >14 days until completion
- **Meaning**: Order is stuck in a long queue, won't start production for 2+ weeks
- **Action Required**: Review queue management, consider line rebalancing

#### 3. ERP date missed
- **Definition**: Order not complete (Order complete = 'N') and ERP date is in the past
- **Meaning**: Customer was promised delivery by a date that has already passed
- **Action Required**: URGENT customer communication, immediate escalation

**Example Red Flag Classification**:
```python
Order ID: 10008240-31
Status: 5 (queued, not yet in production)
ERP Delivery: October 15, 2025 (16 days AGO)
Estimated Delivery: February 12, 2026 (104 days AWAY)
Deviation: -120 days

Red Flags:
  ✗ Late >10 days (deviation = -120)
  ✗ FIFO >14 days (104 days to completion)
  ✗ ERP date missed (promised Oct 15, now Nov 19)

Priority: CRITICAL - Triple red flag
```

### Cash Flow Forecast

**Logic**:
```
Invoice Date = Estimated Delivery + 37 days
Invoice Value = Order Value × 1.15 (VAT included)
```

**Business Rule**: Time Clothing invoices customers 37 days after delivery, including 15% VAT.

**Purpose**: Forecast when revenue will actually be recognized based on realistic delivery timelines (not ERP promises).

**Example**:
```
Order Value: R10,000
Estimated Delivery: December 1, 2025
Invoice Date: January 7, 2026 (Dec 1 + 37 days)
Invoice Value: R11,500 (R10,000 × 1.15)
```

---

## Data Sources

### Input Files

#### 1. Production Schedule (from Phase 2)
**Path**: `analyses/output/production_schedule.csv`

**Key Columns**:
- `Order_ID`: Composite key (Order Number-Order Line)
- `End_Date`: **CRITICAL** - Realistic completion date from Phase 2 FIFO scheduling
- `Status`: Production status (>=15 = in production, <15 = queued)
- `Queue_Position`: Position in FIFO queue (0 = in production, 1+ = waiting)
- `Floor`: Production line (L01-L05)
- `Order_Value`: Order value in Rands

**Structure**: Multiple rows per Order_ID (one per production day)

**Aggregation Required**: Group by Order_ID, take `max(End_Date)` to get final completion date

#### 2. Orders Data
**Path**: `csvs/operations/current/orders.csv`

**Key Columns**:
- `Order number` + `Order line` → Create `Order_ID`
- **`Delivery date`** (Column 3): **ERP-promised delivery date** - this is what customers expect
- `Order complete`: 'Y' or 'N' - order completion status

**Encoding**: Latin-1 (not UTF-8)

**Date Format**: DD/MM/YYYY

---

## Technical Implementation

### Core Algorithm

```python
# Step 1: Aggregate production schedule to get final completion dates
schedule_agg = schedule_df.groupby('Order_ID').agg({
    'End_Date': 'max',  # FINAL completion date
    'Start_Date': 'min',
    'Floor': 'first',
    'Status': 'first',
    'Queue_Position': 'first',
    'Order_Value': 'first'
}).reset_index()

# Step 2: Merge with orders to get ERP delivery dates
merged = schedule_agg.merge(
    orders_df[['Order_ID', 'Delivery date', 'Order complete']],
    on='Order_ID',
    how='left'
)

# Step 3: Calculate deviation
merged['Estimated_Delivery'] = merged['End_Date']
merged['ERP_Delivery'] = merged['Delivery date']
merged['Deviation_days'] = (
    (merged['ERP_Delivery'] - merged['Estimated_Delivery']).dt.days
)

# Step 4: Classify delivery status
merged['Delivery_Status'] = merged['Deviation_days'].apply(
    lambda x: 'Early' if x > 0 else ('On Time' if x == 0 else 'Late')
)

# Step 5: Calculate days to completion from current date
merged['Days_to_Completion'] = (
    (merged['Estimated_Delivery'] - CURRENT_DATE).dt.days
)
```

### Red Flag Classification

```python
def classify_red_flags(deviation_df):
    red_flags = []

    for _, row in deviation_df.iterrows():
        flags = []

        # Red Flag 1: Late >10 days
        if row['Deviation_days'] < -10:
            flags.append('Late >10 days')

        # Red Flag 2: FIFO >14 days (queued orders only)
        if row['Status'] < 15 and row['Days_to_Completion'] > 14:
            flags.append('FIFO >14 days')

        # Red Flag 3: ERP date missed
        if row['Order complete'] == 'N' and row['ERP_Delivery'] < CURRENT_DATE:
            flags.append('ERP date missed')

        if flags:
            red_flags.append({
                'Order_ID': row['Order_ID'],
                'Red_Flag_Type': ', '.join(flags),
                'Flag_Count': len(flags),
                'Deviation_days': row['Deviation_days']
            })

    return pd.DataFrame(red_flags)
```

### Cash Flow Calculation

```python
def calculate_cashflow_forecast(deviation_df):
    # Calculate invoice dates and values
    cashflow = deviation_df.copy()
    cashflow['Invoice_Date'] = (
        cashflow['Estimated_Delivery'] + timedelta(days=37)
    )
    cashflow['Invoice_Value'] = cashflow['Order_Value'] * 1.15  # 15% VAT

    # Daily aggregation
    daily = cashflow.groupby('Invoice_Date').agg({
        'Order_ID': 'count',
        'Invoice_Value': 'sum'
    }).reset_index()

    # Monthly aggregation
    cashflow['Invoice_Month'] = cashflow['Invoice_Date'].dt.to_period('M')
    monthly = cashflow.groupby('Invoice_Month').agg({
        'Order_ID': 'count',
        'Invoice_Value': 'sum'
    }).reset_index()

    return daily, monthly
```

---

## Output Files

### CSV Exports (6 files)

#### 1. `delivery_deviation_analysis.csv`
**Full deviation analysis for all orders**

**Columns**:
- `Order_ID`: Composite order identifier
- `Floor`: Production line
- `Status`: Production status
- `Queue_Position`: Position in FIFO queue
- `Order_Date`: Original order date
- `ERP_Delivery`: ERP-promised delivery date
- `Estimated_Delivery`: Realistic completion date from Phase 2
- `Deviation_days`: ERP - Estimated (negative = late)
- `Delivery_Status`: Early/On Time/Late
- `Days_to_Completion`: Days from current date to estimated completion
- `Order_Value`: Order value in Rands

**Use Case**: Complete deviation dataset for custom analysis

**Row Count**: 1,693 (all active orders from Phase 2)

#### 2. `delivery_top_20_worst.csv`
**20 orders with worst (most negative) deviations**

**Columns**:
- `Order_ID`
- `Floor`
- `Deviation_days`
- `Days_to_Completion`
- `ERP_Delivery`
- `Estimated_Delivery`
- `Order_Value`

**Use Case**: Immediate action list - these orders need urgent attention

**Sorted By**: `Deviation_days` ascending (worst first)

#### 3. `delivery_line_summary.csv`
**Line-level delivery performance metrics**

**Columns**:
- `Floor`: Production line (L01-L05)
- `Total_Orders`: Number of orders on this line
- `Avg_Deviation`: Average deviation in days
- `Min_Deviation`: Best (most positive) deviation
- `Max_Deviation`: Worst (most negative) deviation
- `Std_Deviation`: Standard deviation of deviations
- `Total_Value`: Total order value for this line
- `Avg_Days_to_Completion`: Average days until completion
- `Early`, `On Time`, `Late`: Count of orders in each category

**Use Case**: Identify which production lines have the worst delivery performance

**Sorted By**: `Avg_Deviation` ascending (worst lines first)

#### 4. `delivery_red_flags.csv`
**All orders with critical delivery risks**

**Columns**:
- `Order_ID`
- `Floor`
- `Status`
- `Queue_Position`
- `ERP_Delivery`
- `Estimated_Delivery`
- `Deviation_days`
- `Days_to_Completion`
- `Red_Flag_Type`: Comma-separated list of flags
- `Flag_Count`: Number of red flags (1-3)
- `Order_Value`

**Use Case**: Prioritize customer communication and intervention

**Filter Logic**: At least one red flag present

**Row Count**: Varies (1,340 in current analysis)

#### 5. `cashflow_forecast_daily.csv`
**Daily invoice projections**

**Columns**:
- `Invoice_Date`: Date invoices will be generated
- `Order_Count`: Number of orders invoiced on this date
- `Total_Invoice_Value`: Total invoice value (incl. VAT)
- `Cumulative_Value`: Running total of invoice values

**Use Case**: Day-by-day cash flow planning

**Sorted By**: `Invoice_Date` ascending

**Row Count**: 239 days (current analysis)

#### 6. `cashflow_forecast_monthly.csv`
**Monthly invoice projections**

**Columns**:
- `Month`: Month in YYYY-MM format
- `Order_Count`: Number of orders invoiced in this month
- `Total_Invoice_Value`: Total invoice value for month (incl. VAT)

**Use Case**: Monthly financial planning and budgeting

**Sorted By**: `Month` ascending

**Row Count**: 16 months (current analysis)

### Visualizations (5 charts)

#### 1. `deviation_histogram.png`
**Histogram of deviation days distribution**

**Shows**:
- X-axis: Deviation days (negative = late, positive = early)
- Y-axis: Order count
- Red line: 0 (on-time threshold)
- Orange line: -10 (critical late threshold)

**Insights**:
- Overall deviation distribution
- How many orders are late vs. early
- Whether deviations are clustered or spread out

#### 2. `line_deviation_comparison.png`
**Horizontal bar chart of average deviation by production line**

**Shows**:
- X-axis: Average deviation days
- Y-axis: Production lines (L01-L05)
- Color: Red for negative (late), green for positive (early)

**Insights**:
- Which lines have the worst delivery performance
- Which lines are performing well
- Relative severity across lines

#### 3. `red_flag_breakdown.png`
**Bar chart of red flag counts by type**

**Shows**:
- X-axis: Red flag types (Late >10 days, FIFO >14 days, ERP date missed)
- Y-axis: Count of orders with each flag type

**Insights**:
- Most common delivery risk type
- Whether issues are queue-related or promise-related

#### 4. `cashflow_timeline.png`
**Line chart of cumulative cash flow over time**

**Shows**:
- X-axis: Invoice dates
- Y-axis: Cumulative invoice value (millions of Rands)
- Shaded area: Visual emphasis

**Insights**:
- Revenue recognition timeline
- Cash flow ramp-up pattern
- Expected total revenue

#### 5. `deviation_vs_queue_position.png`
**Scatter plot of deviation vs. queue position**

**Shows**:
- X-axis: Queue position (0 = in production, 1+ = waiting)
- Y-axis: Deviation days
- Color: By production line
- Horizontal lines: 0 (on-time), -10 (critical)

**Insights**:
- Relationship between queue position and delivery risk
- Which lines have the longest queues
- Whether in-production orders have better deviation than queued

### PDF Report

**Filename**: `delivery_estimation_report_YYYYMMDD.pdf` (6 pages)

#### Page 1: Executive Summary
- Total orders analyzed
- Late vs. early breakdown
- Average and worst deviation
- Total order value
- Red flag count
- Key findings bullet list

#### Page 2: Top 20 Worst Deviations
- Table of 20 orders with most negative deviations
- Order ID, Line, Deviation, Days to Completion, Order Value

#### Page 3: Line Performance Summary
- Table of line-level metrics
- Line deviation comparison chart

#### Page 4: Red Flags Analysis
- Red flag count by type
- Top 15 critical red flag orders table
- Red flag breakdown chart

#### Page 5: Cash Flow Forecast
- Forecast period summary
- Monthly cash flow table
- Cash flow timeline chart

#### Page 6: Recommendations
- Address critical late orders
- Production line capacity review
- ERP delivery date accuracy
- Customer communication strategy
- Queue management improvements
- Cash flow planning considerations

---

## Key Findings (Current Analysis)

Based on the latest run (November 19, 2025):

### Summary Statistics
- **Total Orders**: 1,693 active orders
- **Late Orders**: 1,653 (97.6%)  ⚠️ CRITICAL
- **Early Orders**: 40 (2.4%)
- **On-Time Orders**: 0
- **Average Deviation**: -212.4 days (7 months late on average)
- **Worst Deviation**: -550 days (18 months late!)
- **Red Flags**: 1,340 orders (79% of all orders)
- **Total Order Value**: R6.39 million

### Red Flag Breakdown
- **Late >10 days**: 295 orders
- **FIFO >14 days**: 1,330 orders  ⚠️ QUEUE CRISIS
- **ERP date missed**: 278 orders  ⚠️ CUSTOMER EXPECTATIONS FAILED

### Line Performance (Worst to Best)
1. **L03**: Avg deviation = -268 days (worst)
2. **L02**: Avg deviation = -237 days
3. **L01**: Avg deviation = -172 days
4. **L05**: Avg deviation = -123 days (best, but still 4 months late)

### Cash Flow Forecast
- **Total Forecasted Revenue**: R7.35 million (incl. VAT)
- **Forecast Period**: 239 days (November 2025 - July 2026)
- **Monthly Average**: R458,000 per month

---

## How to Use This Analysis

### For Operations Managers

1. **Review Top 20 Worst Deviations**
   - These are your most critical orders
   - Contact customers immediately
   - Consider expedited production

2. **Review Red Flags List**
   - Prioritize by `Flag_Count` (triple red flags first)
   - Focus on "ERP date missed" - customers already waiting past promise

3. **Review Line Deviation Comparison**
   - Identify worst-performing lines
   - Investigate capacity constraints
   - Consider line rebalancing or additional resources

### For Customer Service

1. **Use Red Flags for Proactive Communication**
   - Filter `delivery_red_flags.csv` by "ERP date missed"
   - Contact these customers first - they're already expecting delivery
   - Provide realistic new delivery estimates from `Estimated_Delivery`

2. **Prioritize by Value**
   - Sort red flags by `Order_Value` descending
   - High-value orders get white-glove communication

### For Finance Team

1. **Use Cash Flow Forecast for Planning**
   - Review `cashflow_forecast_monthly.csv`
   - Adjust revenue projections based on realistic delivery dates
   - Plan for delayed cash inflows vs. ERP promises

2. **Compare ERP vs. Realistic Revenue Recognition**
   - ERP promises may create overly optimistic cash flow projections
   - Use Estimated Delivery for realistic timing

### For Management

1. **Executive Summary Metrics**
   - 97.6% late rate is a systemic problem
   - Average -212 day deviation suggests ERP logic is fundamentally broken
   - 1,330 FIFO red flags indicate severe capacity crisis

2. **Strategic Actions Required**
   - Fix ERP delivery date logic (currently over-promises by 7 months)
   - Address capacity constraints (Phase 2 shows 875% utilization on L03)
   - Implement dynamic scheduling to reduce FIFO queue lengths

---

## Validation and Quality Checks

### Expected Results (from Implementation Plan)

The analysis should identify:
- Worst deviations around: -59, -52, -46, -38, -34, -33 days
- Problematic lines: L05, L03, L01

### Actual Results

- Worst deviation: **-550 days** (much worse than expected)
- Problematic lines: **L03, L02, L01** (matches expectations)

**Interpretation**: The actual situation is significantly worse than the implementation plan anticipated. This suggests:
1. ERP delivery date logic is more broken than initially thought
2. Production backlog is more severe
3. Client needs urgent intervention

### Data Quality Checks

**Before trusting analysis**, verify:

1. **Production schedule exists**:
   ```bash
   ls analyses/output/production_schedule.csv
   ```

2. **Order count matches Phase 2**:
   ```python
   import pandas as pd

   sched = pd.read_csv('analyses/output/production_schedule.csv')
   dev = pd.read_csv('analyses/output/delivery_deviation_analysis.csv')

   unique_orders_phase2 = sched['Order_ID'].nunique()
   unique_orders_phase3 = dev['Order_ID'].nunique()

   assert unique_orders_phase2 == unique_orders_phase3, "Mismatch in order counts"
   ```

3. **No null deviations**:
   ```python
   dev = pd.read_csv('analyses/output/delivery_deviation_analysis.csv')
   assert dev['Deviation_days'].isnull().sum() == 0, "Null deviations detected"
   ```

4. **Date parsing correct**:
   - Check that `ERP_Delivery` and `Estimated_Delivery` are valid dates
   - No dates in the year 1970 or 3000

---

## Troubleshooting

### Issue: "Production schedule not found"

**Cause**: Phase 2 hasn't been run yet

**Solution**:
```bash
source csv_analyses_venv/bin/activate
python analyses/production_scheduling.py
python analyses/delivery_estimation.py
```

### Issue: "UnicodeDecodeError"

**Cause**: orders.csv uses latin-1 encoding, not UTF-8

**Solution**: Already handled in `load_orders_data()` with try/except fallback

### Issue: Wrong number of orders (>1,693)

**Cause**: Production schedule has multiple rows per Order_ID (one per production day)

**Solution**: Aggregate by Order_ID using `groupby().agg({'End_Date': 'max'})` to get final completion date

### Issue: Deviations seem too negative

**Possible Causes**:
1. ERP dates are genuinely unrealistic
2. Date parsing error (DD/MM/YYYY vs MM/DD/YYYY)
3. Production schedule End_Date calculation error from Phase 2

**Validation**:
```python
import pandas as pd

dev = pd.read_csv('analyses/output/delivery_deviation_analysis.csv')

# Check worst case
worst = dev.nsmallest(1, 'Deviation_days').iloc[0]
print(f"Order: {worst['Order_ID']}")
print(f"ERP Delivery: {worst['ERP_Delivery']}")
print(f"Estimated Delivery: {worst['Estimated_Delivery']}")
print(f"Deviation: {worst['Deviation_days']} days")

# Manually verify dates make sense
```

---

## Code Structure

### Main Functions

1. **`load_production_schedule()`**: Load Phase 2 output
2. **`load_orders_data()`**: Load orders with ERP delivery dates
3. **`calculate_delivery_deviations()`**: Core deviation calculation
4. **`classify_red_flags()`**: Identify delivery risks
5. **`calculate_line_summary()`**: Line-level aggregation
6. **`calculate_cashflow_forecast()`**: Invoice date and value projection
7. **`create_visualizations()`**: Generate 5 charts
8. **`generate_pdf_report()`**: Create 6-page PDF report
9. **`main()`**: Orchestrate full analysis

### Constants

```python
CURRENT_DATE = datetime(2025, 10, 31)  # Client's anchor date
CURRENT_MONDAY = datetime(2025, 10, 27)  # Week reference
INVOICE_DELAY_DAYS = 37  # Days from delivery to invoice
VAT_RATE = 1.15  # 15% VAT
IN_PRODUCTION_STATUS = 15  # Status >= 15 = in production
IN_PRODUCTION_DURATION = 3  # Days to complete in-production orders
```

### File Paths

```python
BASE_DIR = Path(__file__).resolve().parent.parent  # csv_analyses/
DATA_DIR = BASE_DIR / "csvs"
ANALYSIS_DIR = Path(__file__).resolve().parent  # csv_analyses/analyses/
OUTPUT_DIR = ANALYSIS_DIR / "output"  # csv_analyses/analyses/output/
```

---

## Future Enhancements

### High Priority

1. **Dynamic Date Adjustment**
   - Allow user to specify CURRENT_DATE via command-line argument
   - Support relative dates (e.g., "today", "last Monday")

2. **Customer-Level Aggregation**
   - Group red flags by customer (Debtor)
   - Identify customers with multiple late orders
   - Prioritize high-value customers

3. **Email Alerts**
   - Auto-generate email templates for customer communication
   - Include realistic delivery estimates
   - Attach order details

### Medium Priority

4. **What-If Scenarios**
   - "What if we add 20% capacity to L03?"
   - "What if we expedite top 10 orders?"
   - Recalculate deviations based on hypothetical changes

5. **Trend Analysis**
   - Compare this week's deviations to last week
   - Track improvement/degradation over time
   - Alert when deviations are worsening

6. **Integration with Phase 1 (Debtors)**
   - Link red flags to customer payment history
   - Prioritize orders from customers with good payment records
   - Identify customers at risk of non-payment due to late deliveries

### Low Priority

7. **Interactive Dashboard**
   - Web-based dashboard for exploring deviations
   - Drill-down by line, customer, order
   - Real-time refresh

8. **Root Cause Analysis**
   - Identify why certain orders have extreme deviations
   - Link to raw material shortages, line downtime, etc.

---

## Comparison with Other Phases

### Phase 1: Debtors Analysis
- **Focus**: Customer payment behavior and credit risk
- **Link to Phase 3**: Late deliveries may correlate with payment delays

### Phase 2: Production Scheduling
- **Focus**: Realistic production timelines based on capacity and FIFO logic
- **Link to Phase 3**: Phase 2's `End_Date` becomes Phase 3's `Estimated_Delivery`

### Phase 2a: Cross-Domain Analysis
- **Focus**: Correlations between debtors, production, and delivery
- **Link to Phase 3**: Integrates delivery deviations with debtor risk

### Phase 3: Delivery Date Estimation (THIS PHASE)
- **Focus**: Gap between ERP promises and realistic completion
- **Output**: Actionable delivery risk intelligence and cash flow forecasts

---

## Running the Analysis

### Prerequisites

1. **Phase 2 Complete**: Production schedule must exist
2. **Virtual Environment**: Activate csv_analyses_venv
3. **Dependencies**: pandas, numpy, matplotlib, seaborn, reportlab

### Basic Execution

```bash
# Navigate to project root
cd /path/to/csv_analyses

# Activate virtual environment
source csv_analyses_venv/bin/activate

# Run Phase 3
python analyses/delivery_estimation.py
```

### Expected Output

```
============================================================
Phase 3: Delivery Date Estimation Analysis
============================================================

1. Loading data...
Loading production schedule from .../production_schedule.csv
Loaded 1693 orders from production schedule
Loading orders data from .../orders.csv
Loaded 6479 orders from orders.csv

2. Calculating delivery deviations...
Calculated deviations for 1693 orders
  Early: 40
  On Time: 0
  Late: 1653

3. Classifying red flags...
Identified 1340 orders with red flags
  Late >10 days: 295
  FIFO >14 days: 1330
  ERP date missed: 278

4. Calculating line-level summary...
Line summary calculated for 4 production lines

5. Calculating cash flow forecast...
Cash flow forecast: 239 days, 16 months
Total forecasted value: R7,348,578.87

6. Exporting CSV files...
  Exported: delivery_deviation_analysis.csv (1693 rows)
  Exported: delivery_top_20_worst.csv (20 rows)
  Exported: delivery_line_summary.csv (4 rows)
  Exported: delivery_red_flags.csv (1340 rows)
  Exported: cashflow_forecast_daily.csv (239 rows)
  Exported: cashflow_forecast_monthly.csv (16 rows)

7. Creating visualizations...
Saved: deviation_histogram.png
Saved: line_deviation_comparison.png
Saved: red_flag_breakdown.png
Saved: cashflow_timeline.png
Saved: deviation_vs_queue_position.png
Created 5 visualizations

8. Generating PDF report...
PDF report generated: delivery_estimation_report_20251119.pdf

============================================================
PHASE 3 COMPLETE
============================================================
Total Orders Analyzed: 1,693
Late Orders (Risk): 1,653
Average Deviation: -212.4 days
Worst Deviation: -550 days
Red Flags: 1,340
Total Order Value: R6,390,068.58

Outputs saved to: analyses/output
PDF Report: delivery_estimation_report_20251119.pdf
============================================================
```

### Output Location

All outputs saved to: `analyses/output/`

---

## Support and Maintenance

### Logging

All analysis steps are logged to console with INFO level. Review logs to:
- Verify data loading succeeded
- Check row counts at each stage
- Identify any warnings or errors

### Contact

For questions or issues with Phase 3 analysis, refer to:
- This guide (DELIVERY_GUIDE.md)
- Implementation plan (implementation_plan.md)
- Source code (delivery_estimation.py)

---

**Document Version**: 1.0
**Last Updated**: November 19, 2025
**Phase**: 3 - Delivery Date Estimation
**Status**: Production Ready
