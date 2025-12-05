# Cross-Domain Analysis Guide
**Phase 2a: Debtors + Production Scheduling Integration**

## Overview

The Cross-Domain Analysis integrates customer credit risk data (Phase 1) with production scheduling data (Phase 2) to provide actionable insights for working capital management, priority optimization, and risk mitigation.

**Script Location**: [`analyses/cross_domain_analysis.py`](cross_domain_analysis.py)

## Quick Start

```bash
# Activate virtual environment
source csv_analyses_venv/bin/activate

# Run Phase 2a analysis
python analyses/cross_domain_analysis.py
```

**Output Directory**: `analyses/output/`

**Execution Time**: ~3-5 seconds

---

## Six Core Analyses

### Analysis #1: Customer Creditworthiness vs Production Priority

**Purpose**: Flag orders in production queue from customers with credit issues.

**Business Problem**: You're manufacturing orders for customers who may not be able to pay, tying up working capital and production capacity.

**Key Metrics**:
- Total revenue at risk from high-credit-risk customers
- Revenue currently in production (immediate exposure)
- Revenue in queue (preventable exposure)
- Order counts by risk category (Over Limit, Near Limit)

**Action Items Generated**:
- **URGENT: Hold Production** - For orders from Over Limit customers currently in production
- **URGENT: Require Prepayment** - For queued orders from Over Limit customers
- **Monitor: Expedite Collection** - For Near Limit customers in production
- **Caution: Consider Partial Prepayment** - For Near Limit customers in queue

**CSV Output**: [`cross_domain_high_risk_orders.csv`](output/cross_domain_high_risk_orders.csv)

**Key Columns**:
- `Order_ID`, `Order_Number` - Order identification
- `Debtor`, `Name` - Customer details
- `Risk_Category` - Credit risk classification
- `Queue_Position` - 0 = in production, >0 = waiting
- `Order_Value` - Revenue at stake
- `Balance`, `Credit_Limit` - Customer credit status
- `Start_Date`, `End_Date` - Production schedule
- `Recommended_Action` - Specific action to take
- `Urgency_Score` - Priority ranking (higher = more urgent)

**Example Insights**:
```
High-risk orders identified: 440
  - Over Limit customers: 44 orders
  - Near Limit customers: 396 orders
Total revenue at risk: R 444,496.43
  - Currently in production: R 18,073.00
  - In queue: R 426,423.43
```

**Use Case**: Before starting production each week, review this report and contact customers with Over Limit status to arrange payment or halt production.

---

### Analysis #2: Cash Flow Forecasting

**Purpose**: Project actual cash receipt dates accounting for customer payment delays.

**Business Problem**: Production completion dates don't equal cash receipt dates. Customers take 30-85 days to pay, creating a working capital gap.

**Forecast Logic**:
1. Production End Date → Invoice Date
2. Invoice Date + Payment Terms (default 30 days) → Expected Payment Due Date
3. Expected Due Date + Customer's Avg Days to Pay → Actual Expected Payment Date
4. Risk-adjust based on customer credit category

**Risk Adjustment Factors**:
- Within Limit: 95% confidence (expect to collect 95%)
- Near Limit: 85% confidence
- Over Limit: 50% confidence (high risk of non-payment)
- No Credit Limit: 80% confidence

**CSV Outputs**:
- [`cross_domain_cash_flow_daily.csv`](output/cross_domain_cash_flow_daily.csv) - Day-by-day forecast for next 60 days
- [`cross_domain_cash_flow_weekly.csv`](output/cross_domain_cash_flow_weekly.csv) - Week-by-week rollup

**Daily Forecast Columns**:
- `Date` - Calendar date
- `Gross_Revenue` - Total order value completing on this date
- `Expected_Collection` - Risk-adjusted expected receipts
- `At_Risk_Collection` - Amount at risk due to credit issues
- `Order_Count` - Number of orders
- `Cumulative_Expected` - Running total of expected collections
- `Cumulative_At_Risk` - Running total of at-risk amounts

**Example Insights**:
```
Forecast period: 2025-10-31 to 2025-12-30
Orders in forecast window: 200
Total gross revenue: R 1,676,795.82
Expected collections (risk-adjusted): R 1,356,576.16
At-risk collections: R 320,219.66
Average payment delay: 8 days
Estimated working capital impact: R 44,267.41
```

**Use Case**: Use the weekly forecast for cash flow planning. The `At_Risk_Collection` column shows how much revenue is at risk each week due to credit issues - factor this into working capital planning.

---

### Analysis #3: Customer Delivery Risk Score

**Purpose**: Calculate composite risk score for order delivery and payment success.

**Business Problem**: Some orders are at high risk of delay (overloaded production lines) AND payment issues (credit risk). Need a single score to prioritize customer communication.

**Risk Components** (each scored 0-1, then weighted):
1. **Queue Risk** (25% weight) - Position in production queue
   - Higher queue position = higher risk of delay
2. **Line Risk** (35% weight) - Production line utilization
   - Overloaded lines (500-800% capacity) = higher risk
3. **Credit Risk** (30% weight) - Customer credit category
   - Over Limit = 1.0, Near Limit = 0.5, Within Limit = 0.1
4. **Timeline Risk** (10% weight) - Days until completion
   - Orders far in future = higher uncertainty

**Composite Score Formula**:
```
Delivery_Risk_Score = (Queue_Risk × 0.25) + (Line_Risk × 0.35) +
                      (Credit_Risk × 0.30) + (Timeline_Risk × 0.10)
```

**Risk Categories**:
- **High Risk** (0.6 - 1.0): Urgent customer communication needed
- **Medium Risk** (0.3 - 0.6): Monitor closely
- **Low Risk** (0.0 - 0.3): Standard follow-up

**CSV Output**: [`cross_domain_delivery_risk_scores.csv`](output/cross_domain_delivery_risk_scores.csv) (Top 100 highest-risk orders)

**Key Columns**:
- `Order_ID`, `Order_Number`, `Debtor`, `Name` - Identification
- `Floor` - Production line assignment
- `Queue_Position` - Position in queue
- `Order_Value` - Revenue at stake
- `Risk_Level` - High / Medium / Low
- `Delivery_Risk_Score` - Composite score (0-1)
- `Queue_Risk`, `Line_Risk`, `Credit_Risk`, `Timeline_Risk` - Component scores
- `Days_Until_Production_Complete` - Timeline estimate

**Example Insights**:
```
Risk distribution:
  High Risk: 805 orders (R 4,087,931.86)
  Medium Risk: 846 orders (R 3,275,368.86)
  Low Risk: 42 orders
```

**Use Case**: Sort by `Delivery_Risk_Score` descending. Contact customers with High Risk scores proactively to manage expectations on delivery dates and confirm payment terms.

---

### Analysis #4: Revenue at Risk Analysis

**Purpose**: Layer multiple risk dimensions to quantify total revenue at risk.

**Business Problem**: Need a holistic view of all revenue that's at risk for ANY reason - production delays, credit issues, or high-value concentration.

**Risk Layers**:

**Layer 1: Production Delay Risk**
- Orders in overloaded queues with >90 days until completion
- Risk: Customer cancellation due to unacceptable lead times
- Calculation: `Days_Until_Production_Complete > 90`

**Layer 2: Credit Risk**
- Orders from Over Limit or Near Limit customers
- Risk: Customer unable/unwilling to pay on completion
- Calculation: `Risk_Category IN ('Over Limit', 'Near Limit')`

**Layer 3: High-Value Order Risk**
- Orders in top 10% by value (>90th percentile)
- Risk: Concentration risk - large orders failing have outsized impact
- Calculation: `Order_Value >= 90th percentile`

**Combined Risk Analysis**:
- **Any Risk Factor**: Orders with 1+ risk factors
- **CRITICAL**: Orders with 2+ risk factors (highest urgency)

**CSV Output**: [`cross_domain_revenue_at_risk.csv`](output/cross_domain_revenue_at_risk.csv)

**Key Columns**:
- `Order_ID`, `Order_Number`, `Debtor`, `Name` - Identification
- `Order_Value` - Revenue at stake
- `Risk_Factor_Count` - Number of risk factors (1-3)
- `Delay_Risk`, `Credit_Risk_Flag`, `High_Value_Risk` - Boolean flags for each layer
- `Mitigation_Strategy` - Recommended mitigation actions
- `Days_Until_Production_Complete` - Timeline

**Mitigation Strategies**:
- **Delay Risk**: "Expedite production or notify customer of delay"
- **Credit Risk**: "Require prepayment or hold production"
- **High Value Risk**: "Executive escalation for high-value order"

**Example Insights**:
```
Total active order revenue: R 7,503,296.92

Risk Layer Breakdown:
  Layer 1 - Production Delay (>90 days): 1,013 orders, R 3,960,866.34
  Layer 2 - Credit Risk: 440 orders, R 444,496.43
  Layer 3 - High Value Risk: 172 orders, R 4,307,847.85

Combined Risk Analysis:
  Orders with ANY risk factor: 1,201 (81.9% of revenue)
  CRITICAL (2+ risk factors): 422 (33.8% of revenue)
  Total revenue at risk: R 6,144,748.68
  Critical revenue at risk: R 2,538,613.94
```

**Use Case**: Focus on the 422 CRITICAL orders with 2+ risk factors. These need immediate attention - prioritize, expedite, or require prepayment.

---

### Analysis #5: Customer Lifetime Value vs Production Allocation

**Purpose**: Compare customer value with production queue allocation to identify optimization opportunities.

**Business Problem**: The current FIFO queue treats all customers equally. High-value customers may be stuck in long queues while low-value customers get earlier slots.

**Customer LTV Calculation**:

**Data Source**: `yearly_invoices.csv` (historical invoice data)

**LTV Components**:
1. **Total Revenue**: Sum of all invoices for customer
2. **Order Count**: Number of unique orders
3. **Order Frequency**: Orders per month (tenure-adjusted)
4. **Customer Tenure**: Months since first order
5. **Recent Activity**: Ordered in last 90 days (bonus)

**LTV Score Formula** (normalized 0-1):
```
LTV_Score = (Total_Revenue / Max_Revenue) × 0.5 +
            (Order_Count / Max_Order_Count) × 0.3 +
            (Orders_Per_Month / Max_Frequency) × 0.2
```

**LTV Tiers**:
- **Tier 1 (High)**: LTV Score 0.6 - 1.0
- **Tier 2 (Medium)**: LTV Score 0.3 - 0.6
- **Tier 3 (Low)**: LTV Score 0.0 - 0.3

**Optimization Opportunity Score**:
```
Opportunity = LTV_Score × Queue_Position_Normalized

High opportunity = High LTV customer stuck deep in queue
```

**CSV Output**: [`cross_domain_ltv_optimization.csv`](output/cross_domain_ltv_optimization.csv) (Top 20 expedite candidates)

**Key Columns**:
- `Order_ID`, `Order_Number`, `Debtor`, `Name` - Identification
- `LTV_Tier` - Customer value tier
- `LTV_Score` - Normalized LTV score (0-1)
- `Queue_Position` - Current position in FIFO queue
- `Order_Value` - This order's value
- `Days_Until_Production_Complete` - Current wait time
- `Optimization_Opportunity` - Score for prioritization benefit

**Example Insights**:
```
LTV-based queue analysis:
  Tier 1 (High LTV) customers:
    - 0 orders
    - Avg queue position: N/A
    - Avg wait time: N/A days
  Tier 3 (Low LTV) customers:
    - 1,222 orders
    - Avg queue position: 160.3
    - Avg wait time: 158 days

Potential revenue uplift from re-prioritization: R 0.00
```

**Note**: In this dataset, no Tier 1 customers were identified (all customers have relatively low LTV scores based on invoice history). This suggests either:
1. The business primarily serves many small customers (retail model)
2. Historical invoice data is limited
3. LTV thresholds may need adjustment

**Use Case**: When Tier 1 customers exist, expedite their orders to improve service levels and customer retention. Estimated 10% revenue uplift from improved Tier 1 customer satisfaction.

---

### Analysis #6: Payment Performance by Production Line/Product

**Purpose**: Correlate production lines with customer payment performance.

**Business Problem**: Some production lines may be serving customers who pay slower than others. Need to understand which lines generate better cash flow.

**Metrics Calculated**:

**Per Production Line**:
1. **Order Count**: Number of orders on this line
2. **Total Revenue**: Gross revenue from this line
3. **Avg Payment Days**: Average customer payment delay
4. **Avg Credit Utilization**: Average credit usage of customers
5. **Total Customer Balance**: Sum of outstanding balances

**Risk-Adjusted Metrics**:
- **Risk-Adjusted Revenue**: `Total_Revenue / (Avg_Payment_Days / 30)`
  - Penalizes lines with slow-paying customers
  - Example: R 100K revenue with 60-day payments = R 50K risk-adjusted
- **Revenue Per Order**: `Total_Revenue / Order_Count`
- **Efficiency Score**: `Risk-Adjusted_Revenue / Order_Count`
  - Higher = better line (high revenue, fast payments, efficient)

**CSV Output**: [`cross_domain_floor_payment_performance.csv`](output/cross_domain_floor_payment_performance.csv)

**Key Columns**:
- `Floor` - Production line code (L01, L02, L03, L05)
- `Order_Count` - Number of orders on this line
- `Total_Revenue` - Gross revenue
- `Avg_Payment_Days` - Average days to collect payment
- `Avg_Credit_Utilization` - Average % of credit used by customers
- `Total_Customer_Balance` - Sum of outstanding balances
- `Payment_Delay_Factor` - Ratio of actual payment time to baseline (30 days)
- `Risk_Adjusted_Revenue` - Revenue adjusted for payment delays
- `Revenue_Per_Order` - Average order size
- `Efficiency_Score` - Overall line efficiency (higher = better)

**Example Insights**:
```
Production line payment performance:
  L02:
    Revenue: R 2,847,660.86
    Avg payment delay: 21 days
    Risk-adjusted revenue: R 4,062,473.41
    Efficiency score: 9,068

  L03:
    Revenue: R 2,437,424.89
    Avg payment delay: 35 days
    Risk-adjusted revenue: R 2,092,073.12
    Efficiency score: 3,993

  L01:
    Revenue: R 1,487,477.62
    Avg payment delay: 53 days
    Risk-adjusted revenue: R 848,479.92
    Efficiency score: 2,198

  L05:
    Revenue: R 730,733.55
    Avg payment delay: 36 days
    Risk-adjusted revenue: R 608,389.71
    Efficiency score: 1,816

Best performing line: L02 (fastest payments, highest risk-adjusted revenue)
Worst performing line: L05 (slowest payments, lowest risk-adjusted revenue)
```

**Key Finding**: L02 is the **star performer** - highest revenue AND fastest payments (21 days avg). L01 and L05 have much slower payments (36-53 days), hurting cash flow.

**Use Case**:
1. **Capacity Reallocation**: Consider shifting capacity toward L02 (better cash flow customers)
2. **Customer Management**: Investigate why L01 customers pay so slowly (53 days) - different product types or customer segments?
3. **Credit Terms**: Consider tightening credit terms for customers typically served by L01/L05

---

## Key Business Insights

### Critical Finding: 81.9% of Revenue at Risk

**The Problem**: Analysis #4 reveals that **81.9% of active order revenue** (R 6.1M out of R 7.5M) has at least one risk factor:
- Production delays >90 days
- Credit risk (Over/Near Limit customers)
- High-value concentration risk

**422 orders (33.8% of revenue) are CRITICAL** with 2+ risk factors.

**Root Causes**:
1. **Massive Production Backlog**: Lines running at 500-800% capacity (from Phase 2 analysis)
2. **Credit Management Issues**: 440 orders from high-credit-risk customers
3. **Working Capital Strain**: Average 8-53 day payment delays by line

**Recommended Actions**:
1. **Immediate**: Review the 422 critical-risk orders - require prepayment or hold production
2. **Short-term**: Expedite collections from Near Limit customers (R 396K in queue)
3. **Medium-term**: Add production capacity to clear 90-day+ backlog
4. **Long-term**: Implement priority-based scheduling using LTV scores

---

### Cash Flow Gap Analysis

**The Problem**: Production completion doesn't equal cash receipt.

**Timeline Example** (typical order):
- Today: Order received, enters queue
- Day 158: Production completes (avg queue wait)
- Day 188: Invoice payment due (30-day terms)
- Day 196: Actual payment received (8-day avg delay)

**Total**: 196 days from order to cash = 6.5 months

**Working Capital Impact**: R 44K+ tied up in slow-paying customers

**Mitigation**:
- Use Analysis #2 daily forecast for cash flow planning
- Flag customers with >30 day payment history for deposits
- Negotiate shorter payment terms with high-value customers

---

### Production Line Performance Disparity

**The Problem**: L02 generates 2.7x better cash flow than L01 (efficiency score: 9,068 vs 2,198)

**Why?**:
- L02 customers pay in 21 days (excellent)
- L01 customers pay in 53 days (poor - 77% slower)

**Hypothesis**: Different product types or customer segments?
- L02 may serve retailers (fast-moving inventory, quick payment)
- L01 may serve distributors (slower inventory turns, slower payment)

**Action**: Investigate customer/product mix by line and consider reallocating capacity to favor L02-type customers.

---

## Integration with Other Phases

### Phase 1 (Debtors Analysis)
**Data Consumed**:
- Customer credit limits and balances
- Credit risk classifications
- Payment history (Avg Days to Pay)

**Value Add**: Phase 2a takes Phase 1's customer risk data and applies it to the production schedule to identify which *specific orders* are at risk.

### Phase 2 (Production Scheduling)
**Data Consumed**:
- Production schedule with dates and queue positions
- Order values and priorities
- Line utilization metrics

**Value Add**: Phase 2a takes Phase 2's production timeline and adjusts it for payment delays to show *actual cash receipt dates*, not just production completion dates.

### Phase 3 (Delivery Estimation) - Future
**Data to Provide**:
- Delivery risk scores per order
- Expected completion dates adjusted for credit risk
- Customer communication priority list

**Value Add**: Phase 2a will provide delivery risk context to Phase 3's delivery promise calculations.

### Phase 4 (Integrated Reporting) - Future
**Data to Provide**:
- Executive summary metrics (% revenue at risk, cash flow forecast)
- High-priority action items (critical risk orders)
- Performance benchmarks (line efficiency scores)

---

## Technical Implementation

### Data Flow

```
Phase 1 (Debtors) → debtors_df
Phase 2 (Production) → schedule_df
Invoice History → invoices_df
         ↓
   merge_cross_domain_data()
         ↓
   merged_df (unified dataset)
         ↓
    ┌────────┴────────┐
    ↓                 ↓
LTV Calculation    6 Analyses
    ↓                 ↓
ltv_df          results dict
         ↓
  CSV Outputs (7 files)
```

### Key Functions

**Data Loading**:
- `load_debtors_data()` - From Phase 1
- `load_orders_data()` - From Phase 2
- `calculate_production_schedule()` - From Phase 2
- `load_invoices_data()` - New in Phase 2a

**Core Integration**:
- `merge_cross_domain_data()` - Joins orders → debtors → schedule
- `calculate_customer_ltv()` - Aggregates invoice history

**Analysis Functions** (each returns dict with DataFrames and metrics):
1. `analyze_creditworthiness_vs_priority()`
2. `analyze_cash_flow_forecast()`
3. `analyze_delivery_risk_score()`
4. `analyze_revenue_at_risk()`
5. `analyze_ltv_vs_allocation()`
6. `analyze_payment_by_floor()`

**Output**:
- `save_analysis_outputs()` - Generates 7 CSV files

### Performance

**Execution Time**: ~3-5 seconds
**Data Processed**:
- 1,075 customer records
- 6,479 orders
- 1,693 scheduled order lines
- 21,063 invoices

**Memory Usage**: Peak ~50MB (pandas DataFrames)

---

## Extending the Analysis

### Adding New Risk Factors

Edit `analyze_delivery_risk_score()` to add new risk components:

```python
# New risk component: Supplier delay risk
active_orders['Supplier_Risk'] = check_supplier_delays(active_orders)

# Update composite score formula
active_orders['Delivery_Risk_Score'] = (
    active_orders['Queue_Risk'] * 0.20 +       # Reduced weight
    active_orders['Line_Risk'] * 0.30 +        # Reduced weight
    active_orders['Credit_Risk'] * 0.25 +      # Reduced weight
    active_orders['Timeline_Risk'] * 0.10 +
    active_orders['Supplier_Risk'] * 0.15      # New component
)
```

### Adjusting LTV Calculation

Edit `calculate_customer_ltv()` to modify tier thresholds or weighting:

```python
# More aggressive tier thresholds
ltv_metrics['LTV_Tier'] = pd.cut(
    ltv_metrics['LTV_Score'],
    bins=[0, 0.2, 0.5, 1.0],  # Changed from 0.3, 0.6
    labels=['Tier 3 (Low)', 'Tier 2 (Medium)', 'Tier 1 (High)'],
    include_lowest=True
)

# Different weighting
ltv_metrics['LTV_Score'] = (
    ltv_metrics['Total_Revenue'] / ltv_metrics['Total_Revenue'].max() * 0.6 +  # Increased
    ltv_metrics['Order_Count'] / ltv_metrics['Order_Count'].max() * 0.2 +      # Decreased
    (ltv_metrics['Orders_Per_Month'] / ltv_metrics['Orders_Per_Month'].max()).fillna(0) * 0.2
)
```

### Custom Risk Adjustments

Edit `analyze_cash_flow_forecast()` to adjust confidence levels:

```python
# More conservative risk adjustments
risk_adjustment_factors = {
    'Within Limit': 0.90,    # Changed from 0.95
    'Near Limit': 0.70,      # Changed from 0.85
    'Over Limit': 0.30,      # Changed from 0.50
    'No Credit Limit': 0.60  # Changed from 0.80
}
```

---

## Troubleshooting

### Issue: "No LTV data available"

**Cause**: `yearly_invoices.csv` file not found or empty

**Solution**:
1. Verify file exists: `csvs/finance/invoices_and_debtors/yearly_invoices.csv`
2. Check file size: `ls -lh csvs/finance/invoices_and_debtors/yearly_invoices.csv`
3. Analysis #5 will be skipped if no invoice data available

### Issue: "Missing debtor link: N orders"

**Cause**: Orders in schedule have no matching debtor in debtors master file

**Impact**: These orders will have NaN for credit risk fields

**Solution**:
- Check raw `orders.csv` for orders with blank `Debtor` field
- Cross-reference `Account number` in debtors master file
- If mismatch found, update data or mapping logic

### Issue: All customers showing "Tier 3 (Low)" LTV

**Cause**: LTV thresholds too aggressive, or limited invoice history

**Solutions**:
1. Lower tier thresholds (see "Adjusting LTV Calculation" above)
2. Verify `yearly_invoices.csv` has sufficient historical data
3. Check LTV score distribution: `ltv_df['LTV_Score'].describe()`

### Issue: "Revenue at risk" percentages too high

**Cause**: Severe production backlog and/or credit issues (not a bug!)

**Context**: 81.9% revenue at risk is a **real business problem**:
- Production lines at 500-800% capacity (Phase 2 finding)
- 440 orders from high-credit-risk customers
- Massive 90+ day backlogs

**Solutions**: Business process changes needed (not code changes):
1. Add production capacity
2. Tighten credit policies
3. Implement priority-based scheduling

---

## Future Enhancements

### Phase 2a.1: PDF Report Generation

Add comprehensive PDF report combining all 6 analyses:
- Executive summary with key metrics
- Visualizations for each analysis
- Action item dashboard
- Follows Phase 1/2 PDF patterns

**Files to Create**:
- `generate_cross_domain_pdf_report()` function
- Matplotlib visualizations for each analysis

### Phase 2a.2: Interactive Dashboards

Create Jupyter notebook for interactive exploration:
- Plotly/Bokeh interactive charts
- Customer drilldown capability
- What-if scenario modeling

**Notebook Structure**:
- `cross_domain_dashboard.ipynb`
- Imports Phase 2a results
- Interactive widgets for filtering

### Phase 2a.3: Automated Alerts

Email/SMS notifications for critical events:
- New Over Limit customer enters production
- Critical risk order (2+ factors) detected
- Cash flow forecast drops below threshold

**Implementation**:
- Add `send_alerts()` function
- SMTP integration for emails
- Twilio integration for SMS

---

## Conclusion

Phase 2a provides **actionable intelligence** by combining customer credit risk with production scheduling. The six analyses deliver specific recommendations for:

1. **Risk Mitigation**: 422 critical orders need immediate attention
2. **Cash Flow Management**: R 1.36M expected in 60 days (risk-adjusted)
3. **Customer Communication**: 805 high-risk deliveries to proactively manage
4. **Capacity Optimization**: Prioritize L02 (best payment performance)
5. **Working Capital**: R 6.1M (81.9%) revenue at risk requires mitigation

**Key Success**: Phase 2a turns data into **decisions** - specific orders to hold, customers to contact, and capacity to reallocate.

---

## Support

For questions or issues:
1. Review this guide first
2. Check existing Phase 1/2 guides for foundational concepts
3. Examine CSV outputs in `analyses/output/`
4. Review script logging output for detailed execution trace

**Version**: 1.0.0 (Phase 2a)
**Last Updated**: 2025-11-19
**Script**: [`cross_domain_analysis.py`](cross_domain_analysis.py)
