# Implementation Plan: Time Clothing Data Analysis System
## Phased Development for Claude Code

---

## Project Context

**Client**: Time Clothing (South African clothing manufacturer)
**Data Source**: 18 CSV files from SFTP server, organized into hierarchical structure
**Goal**: Automate three key business analyses:
1. Debtors aging and risk analysis
2. Production scheduling with FIFO queue logic
3. Delivery date estimation with deviation tracking

---

## Data Files Required

### Primary Files
- `csvs/reference/master_data/debtors_master_file_listing.csv` (1,076 customers)
- `csvs/operations/current/orders.csv` (6,403 orders)
- `csvs/reference/lookup_tables/table-floor.csv` (production line capacities)
- `csvs/reference/lookup_tables/table-status.csv` (status code definitions)

### Key CSV Columns

**orders.csv structure:**
- Column 3: Order Date (YYYY-MM-DD format)
- Column 14: Quantity Supplied
- Column 15: Order Complete (Y/N)
- Column 16: Sales Price per item
- Column 21: Line Code (L01-L06)
- Column 22: Line Description
- Column 23: Status Code (numeric: <15, ≥15, 20)

**debtors_master_file_listing.csv structure:**
- Customer Code, Name
- Balance (outstanding amount)
- Credit Limit
- Average Days to Pay

**table-floor.csv structure:**
- Line Code (L01-L06)
- Line Description
- Daily Capacity (units per day)

---

## PHASE 1: Debtors Report (SIMPLEST - START HERE)

### 1.1 Basic Debtors Analysis

**Objective**: Replicate the debtors aging and risk report

**Input**: `debtors_master_file_listing.csv`

**Processing Steps**:
```python
# Step 1: Load and clean data
import pandas as pd

df = pd.read_csv('csvs/reference/master_data/debtors_master_file_listing.csv')

# Convert numeric columns
df['Balance'] = pd.to_numeric(df['Balance'], errors='coerce')
df['Credit_Limit'] = pd.to_numeric(df['Credit_Limit'], errors='coerce')
df['Avg_Days_Pay'] = pd.to_numeric(df['Average_Days_to_Pay'], errors='coerce')

# Step 2: Filter active debtors
active_debtors = df[df['Balance'] > 0].copy()

# Step 3: Calculate credit utilization
active_debtors['Credit_Used_Pct'] = (
    active_debtors['Balance'] / active_debtors['Credit_Limit'] * 100
).round(2)

# Step 4: Risk classification
def classify_risk(row):
    if pd.isna(row['Credit_Limit']) or row['Credit_Limit'] == 0:
        return 'No Credit Limit'
    elif row['Credit_Used_Pct'] > 100:
        return 'Over Limit'
    elif row['Credit_Used_Pct'] >= 90:
        return 'Near Limit'
    else:
        return 'Within Limit'

active_debtors['Risk_Category'] = active_debtors.apply(classify_risk, axis=1)
```

**Output Requirements**:
1. **Top 10 Customers by Balance** (sorted descending)
   - Columns: Customer Code, Name, Balance, Risk Category
   
2. **Over-Limit Accounts** (Critical risk)
   - List all customers where Balance > Credit Limit
   
3. **Near-Limit Accounts** (Warning)
   - List all customers where 90% ≤ Credit Used < 100%
   
4. **Zero-Credit-Limit High-Risk Accounts**
   - Customers with Balance > 0 but no credit limit set
   
5. **Aging Statistics**
   - Average Days to Pay (mean)
   - Median Days to Pay
   - Slowest payer (max days)
   - Fastest payer (min days, excluding zeros)

**Output Format**: PDF report with sections matching client's example

**File to Create**: `debtors_analysis.py`

**Dependencies**: pandas, matplotlib (for optional charts)

**Validation**: Compare output against client's example:
- Top debtor should be BIS002 – Metaversel CC (602,209)
- 4 over-limit accounts should be identified
- Average days should be ~46.8 days

---

## PHASE 2: Production Scheduling (MODERATE COMPLEXITY)

### 2.1 Production Queue and Gantt Chart

**Objective**: Calculate when each order will be produced based on FIFO logic

**Inputs**: 
- `orders.csv`
- `table-floor.csv`

**Key Business Rules**:

1. **Status Code Logic**:
   - Status = 20 → Order finished (exclude from analysis)
   - Status ≥ 15 → Already in production (3-day completion rule)
   - Status < 15 → Not started (FIFO queue)

2. **FIFO Queue Rules**:
   - Orders sorted by: Status (ascending) → Order Date (ascending)
   - Each order blocks the production line until complete
   - No parallel processing on same line

3. **Production Duration Calculation**:
   ```python
   import math
   production_days = math.ceil(quantity / line_capacity)
   ```

4. **Date Calculation**:
   ```python
   # For Status ≥ 15:
   start_date = current_monday  # Fixed reference date
   end_date = start_date + timedelta(days=3)
   
   # For Status < 15 (FIFO):
   start_date = previous_order_end_date_on_same_line
   end_date = start_date + timedelta(days=production_days)
   ```

**Processing Steps**:

```python
import pandas as pd
import math
from datetime import datetime, timedelta

# Step 1: Load data
orders = pd.read_csv('csvs/operations/current/orders.csv')
capacities = pd.read_csv('csvs/reference/lookup_tables/table-floor.csv')

# Step 2: Extract relevant columns
# Assuming column indices based on client docs
orders_clean = orders.iloc[:, [2, 13, 14, 15, 20, 21, 22]].copy()
orders_clean.columns = [
    'OrderDate', 'Quantity', 'OrderComplete', 
    'UnitPrice', 'LineCode', 'LineDesc', 'Status'
]

# Step 3: Filter out completed orders
active = orders_clean[
    (orders_clean['OrderComplete'] != 'Y') & 
    (orders_clean['Status'] != 20)
].copy()

# Step 4: Merge with line capacities
active = active.merge(
    capacities[['LineCode', 'DailyCapacity']], 
    on='LineCode', 
    how='left'
)

# Step 5: Calculate production duration
active['ProductionDays'] = active.apply(
    lambda row: math.ceil(row['Quantity'] / row['DailyCapacity']),
    axis=1
)

# Step 6: Sort for FIFO processing
active = active.sort_values(['Status', 'OrderDate'])

# Step 7: Calculate start/end dates per line
def calculate_schedule(df, current_monday):
    results = []
    line_end_dates = {}  # Track when each line becomes free
    
    for idx, order in df.iterrows():
        line = order['LineCode']
        
        if order['Status'] >= 15:
            # Already in production
            start = current_monday
            end = start + timedelta(days=3)
        else:
            # FIFO queue
            if line not in line_end_dates:
                line_end_dates[line] = current_monday
            
            start = line_end_dates[line]
            end = start + timedelta(days=order['ProductionDays'])
            line_end_dates[line] = end
        
        results.append({
            'OrderID': idx,
            'LineCode': line,
            'Status': order['Status'],
            'StartDate': start,
            'EndDate': end,
            'Duration': order['ProductionDays']
        })
    
    return pd.DataFrame(results)

# Assume current date is 2025-10-28 (Monday before Oct 31)
current_monday = datetime(2025, 10, 28)
schedule = calculate_schedule(active, current_monday)
```

**Output Requirements**:

1. **Production Schedule Table**
   - OrderID, LineCode, Status, StartDate, EndDate, ProductionDays
   - Sorted by LineCode then StartDate

2. **Gantt Chart (Visual)**
   - X-axis: Dates (October-November 2025)
   - Y-axis: Production lines (L01-L06)
   - Colored bars showing when each order occupies a line
   - Identify gaps (idle time)

3. **Line Utilization Summary**
   - Per line: Total busy days, idle days, utilization %
   - Identify bottleneck lines

**File to Create**: `production_scheduling.py`

**Dependencies**: pandas, matplotlib (for Gantt chart)

**Validation**: 
- Orders with Status ≥ 15 should all show 3-day duration
- FIFO orders should stack sequentially per line
- No date overlaps on same line

---

## PHASE 3: Delivery Date Estimation (MOST COMPLEX)

### 3.1 Realistic Delivery Forecasting

**Objective**: Calculate realistic delivery dates and compare against ERP expectations

**Inputs**:
- `orders.csv` (all columns)
- `table-floor.csv`
- Production schedule from Phase 2

**Key Business Rules**:

1. **Current Date Assumption**: 
   - October 31, 2025 (client's anchor date)

2. **Delivery Date Logic**:
   - Status ≥ 15: EstDel = Current Date + 3 days = Nov 3, 2025
   - Status < 15: EstDel = Production End Date (from FIFO calculation)

3. **Deviation Metric**:
   ```
   Deviation_days = ERP_Expected_Delivery - Estimated_Delivery
   
   Negative deviation = ERP promised too early (RISK)
   Positive deviation = ERP is conservative (SAFE)
   ```

4. **Red Flag Conditions**:
   - Deviation < -10 days (delivery >10 days later than promised)
   - Status < 15 AND FIFO pushes completion >14 days from today
   - OrderComplete = N AND ERP Date < Current Date (already missed)

**Processing Steps**:

```python
import pandas as pd
from datetime import datetime, timedelta

# Step 1: Load production schedule from Phase 2
schedule = pd.read_csv('production_schedule.csv')

# Step 2: Load orders with ERP expected dates
orders = pd.read_csv('csvs/operations/current/orders.csv')

# Assume column 18 has ERP expected delivery date
orders_analysis = orders.iloc[:, [0, 2, 13, 14, 17, 20, 22]].copy()
orders_analysis.columns = [
    'OrderID', 'OrderDate', 'Quantity', 'OrderComplete',
    'ERP_DeliveryDate', 'LineCode', 'Status'
]

# Step 3: Merge with schedule to get EstDel
orders_analysis = orders_analysis.merge(
    schedule[['OrderID', 'EndDate']], 
    on='OrderID', 
    how='left'
)
orders_analysis.rename(columns={'EndDate': 'EstDel'}, inplace=True)

# Step 4: Convert dates
orders_analysis['ERP_DeliveryDate'] = pd.to_datetime(
    orders_analysis['ERP_DeliveryDate']
)
orders_analysis['EstDel'] = pd.to_datetime(orders_analysis['EstDel'])

# Step 5: Calculate deviation
orders_analysis['Deviation_days'] = (
    orders_analysis['ERP_DeliveryDate'] - orders_analysis['EstDel']
).dt.days

# Step 6: Identify red flags
current_date = datetime(2025, 10, 31)

orders_analysis['RedFlag_Type'] = orders_analysis.apply(
    lambda row: classify_red_flag(row, current_date), 
    axis=1
)

def classify_red_flag(row, current_date):
    flags = []
    
    if row['Deviation_days'] < -10:
        flags.append('Late >10 days')
    
    if row['Status'] < 15:
        days_to_completion = (row['EstDel'] - current_date).days
        if days_to_completion > 14:
            flags.append('FIFO >14 days')
    
    if row['OrderComplete'] == 'N' and row['ERP_DeliveryDate'] < current_date:
        flags.append('ERP date missed')
    
    return '; '.join(flags) if flags else 'OK'
```

**Output Requirements**:

1. **Deviation Analysis Table**
   - Top 20 worst deviations (most negative)
   - Columns: OrderID, LineCode, Status, ERP_Date, EstDel, Deviation_days, RedFlag

2. **Line-Level Summary**
   - Per production line:
     - Average deviation
     - Number of red flags
     - Worst case order
   - Sort by most problematic lines first

3. **Red Flag Report**
   - Count of orders by flag type
   - List of critical orders requiring immediate action

4. **Cashflow Forecast** (Extended Analysis)
   ```python
   # Invoice date = Delivery date + 37 days
   orders_analysis['InvoiceDate'] = orders_analysis['EstDel'] + timedelta(days=37)
   
   # Invoice value = Quantity × UnitPrice × 1.15 (VAT)
   orders_analysis['InvoiceValue'] = (
       orders_analysis['Quantity'] * 
       orders_analysis['UnitPrice'] * 
       1.15
   )
   
   # Group by month
   monthly_cashflow = orders_analysis.groupby(
       pd.Grouper(key='InvoiceDate', freq='ME')
   )['InvoiceValue'].sum()
   ```

**File to Create**: `delivery_estimation.py`

**Dependencies**: pandas, matplotlib (for deviation histogram)

**Validation**:
- Client reported deviations: -59, -52, -46, -38, -34, -33 days
- Most problematic lines: L05, L03, L01
- All Status ≥ 15 should show EstDel = Nov 3, 2025

---

## PHASE 4: Integrated Reporting System

### 4.1 Automated Report Generation

**Objective**: Create a unified system that runs all three analyses and produces a comprehensive PDF report

**Files to Create**:

1. **`run_all_analyses.py`** (main orchestrator)
2. **`report_generator.py`** (PDF output using ReportLab)
3. **`config/analysis_config.yaml`** (configuration)

**Report Structure**:

```
===============================================
TIME CLOTHING - OPERATIONS ANALYSIS REPORT
Generated: [Timestamp]
===============================================

SECTION 1: DEBTORS ANALYSIS
----------------------------
1.1 Top 10 Customers by Balance
1.2 Over-Limit Accounts (CRITICAL)
1.3 Near-Limit Accounts (WARNING)
1.4 Zero-Credit-Limit Accounts
1.5 Aging Statistics

SECTION 2: PRODUCTION SCHEDULING
--------------------------------
2.1 Production Schedule (Next 30 Days)
2.2 Gantt Chart (Visual)
2.3 Line Utilization Summary
2.4 Bottleneck Analysis

SECTION 3: DELIVERY ESTIMATION
------------------------------
3.1 Top 20 At-Risk Orders
3.2 Deviation Analysis by Line
3.3 Red Flag Summary
3.4 Cashflow Forecast (Next 60 Days)

APPENDIX
--------
A. Data Sources and Timestamps
B. Assumptions and Parameters
C. Methodology Notes
```

**Dependencies**: 
- pandas
- matplotlib
- reportlab (for PDF generation)
- pyyaml (for config)

---

## PHASE 5: Dashboard (Optional Enhancement)

### 5.1 Interactive Web Dashboard

**Technology Stack**: Streamlit or Dash

**Features**:
- Real-time upload of updated CSV files
- Interactive filters (date range, line, customer)
- Live Gantt chart with zoom/pan
- Export to Excel/PDF
- Configurable alert thresholds

**File to Create**: `dashboard_app.py`

---

## Implementation Order for Claude Code

### Priority 1: Core Functionality
```bash
1. debtors_analysis.py          # Start here - simplest logic
2. production_scheduling.py     # Medium complexity
3. delivery_estimation.py       # Most complex - builds on #2
```

### Priority 2: Integration
```bash
4. run_all_analyses.py          # Orchestrator
5. report_generator.py          # PDF output
```

### Priority 3: Enhancement
```bash
6. Add error handling and logging
7. Create unit tests
8. Add CLI arguments
9. Dashboard (optional)
```

---

## Key Validation Points

**After Phase 1 (Debtors)**:
- ✓ Top debtor = BIS002 Metaversel (602,209)
- ✓ 4 over-limit accounts identified
- ✓ Average days to pay ≈ 46.8

**After Phase 2 (Scheduling)**:
- ✓ All Status ≥ 15 orders show 3-day duration
- ✓ No overlapping dates on same line
- ✓ FIFO ordering maintained

**After Phase 3 (Delivery)**:
- ✓ Worst deviations match client examples (-59 to -33 days)
- ✓ L05, L03, L01 identified as problematic lines
- ✓ All Status ≥ 15 have EstDel = Nov 3, 2025

---

## Common Pitfalls to Avoid

1. **Column Index Confusion**: Client PDFs reference "Column 15", "Column 23", etc.
   - Python uses 0-based indexing
   - Always verify column names after loading

2. **Date Parsing**: Multiple date formats may exist
   - Use `pd.to_datetime(..., errors='coerce')`
   - Check for nulls after conversion

3. **Data Type Issues**: 
   - Status codes may be strings ("15") instead of integers
   - Convert explicitly: `pd.to_numeric(..., errors='coerce')`

4. **FIFO Edge Cases**:
   - What if multiple orders have same Status AND OrderDate?
   - Use secondary sort key (OrderID) for consistency

5. **Line Capacity Mismatches**:
   - Not all orders may have matching line codes in table-floor.csv
   - Handle missing capacities gracefully

---

## Testing Strategy

### Unit Tests
```python
# test_debtors.py
def test_credit_utilization_calculation():
    assert calculate_credit_used(1000, 500) == 200.0

# test_scheduling.py
def test_fifo_ordering():
    orders = [
        {'Status': 10, 'OrderDate': '2025-01-02'},
        {'Status': 10, 'OrderDate': '2025-01-01'},
        {'Status': 5, 'OrderDate': '2025-01-03'}
    ]
    sorted_orders = apply_fifo_sort(orders)
    assert sorted_orders[0]['Status'] == 5

# test_delivery.py
def test_deviation_calculation():
    erp_date = datetime(2025, 11, 1)
    est_date = datetime(2025, 11, 10)
    assert calculate_deviation(erp_date, est_date) == -9
```

### Integration Tests
```python
# test_integration.py
def test_end_to_end_report():
    # Run all three analyses
    debtors_result = run_debtors_analysis()
    schedule_result = run_scheduling_analysis()
    delivery_result = run_delivery_analysis()
    
    # Generate report
    report_path = generate_pdf_report(
        debtors_result, 
        schedule_result, 
        delivery_result
    )
    
    assert os.path.exists(report_path)
```

---

## Success Criteria

The implementation is complete when:

1. ✅ All three analyses run without errors on client's CSV files
2. ✅ Output reports match client's PDF examples in structure
3. ✅ Key metrics validated (top debtors, deviations, line utilization)
4. ✅ PDF report generates successfully
5. ✅ Code is documented with docstrings
6. ✅ Basic unit tests pass
7. ✅ Can be run with single command: `python run_all_analyses.py`

---

## Next Steps for Claude Code

**START WITH**: Phase 1 - Debtors Analysis
```bash
claude-code create debtors_analysis.py
```

**Prompt for Claude Code**:
```
Create a Python script that analyzes debtors data from 
'csvs/reference/master_data/debtors_master_file_listing.csv'.

Requirements:
1. Load CSV with pandas
2. Filter for customers with Balance > 0
3. Calculate credit utilization percentage
4. Classify risk: Over Limit, Near Limit, Within Limit, No Credit Limit
5. Generate outputs:
   - Top 10 customers by balance
   - List of over-limit accounts
   - List of near-limit accounts (>=90% utilization)
   - List of zero-credit-limit accounts
   - Aging statistics (mean, median, min, max days to pay)
6. Print results to console
7. Save results to CSV files

Expected top debtor: BIS002 Metaversel CC with balance 602,209
Expected average days to pay: ~46.8 days
```

**Once Phase 1 validates successfully, proceed to Phase 2.**

---

## Additional Notes

### Data Assumptions
- Current date: October 31, 2025
- Current Monday reference: October 28, 2025
- CSV extract end date: November 4, 2025
- Invoice lag: 37 days after delivery
- VAT rate: 15%

### Line Capacities (from table-floor.csv)
- L01 (Shirts/Blouses): 670 units/day
- L02 (Jackets/Dresses): 300 units/day
- L03 (Trousers): 450 units/day
- L04 (T-shirts/Golfers): 400 units/day
- L05 (Outerwear/Coats): 200 units/day
- L06 (Trousers line): 200 units/day

### Contact
For questions or clarifications, refer back to:
- `Delivery_Model_Summary_v2.pdf`
- `Debtors_Report.pdf`
- `Production_Scheduling_Summary.pdf`
