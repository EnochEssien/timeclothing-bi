# Production Scheduling Analysis Guide

**Phase 2: Production Scheduling & FIFO Queue Management**

Time Clothing Business Analysis System

---

## Overview

The Production Scheduling Analysis provides a complete view of your manufacturing pipeline, calculating realistic production timelines using FIFO (First-In-First-Out) queue logic. This system helps you:

- **Predict when each order will complete** based on production line capacity
- **Identify bottlenecks** across your manufacturing floors
- **Visualize your production pipeline** with Gantt charts
- **Optimize resource allocation** by understanding line utilization
- **Communicate realistic delivery dates** to customers

---

## Quick Start

```bash
# From project root
cd csv_analyses
source csv_analyses_venv/bin/activate

# Run production scheduling analysis
python analyses/production_scheduling.py
```

### What Happens When You Run It

1. **Loads Data**: Reads orders and floor capacity data (~1,700+ active orders)
2. **Filters**: Excludes completed orders (Status=20 or Order complete='Y')
3. **Merges**: Combines order data with production line capacities
4. **Calculates**: Applies FIFO logic to determine start/end dates for each order
5. **Analyzes**: Computes line utilization and identifies bottlenecks
6. **Generates Reports**: Creates CSV files, charts, and comprehensive PDF
7. **Saves Output**: All reports saved to `analyses/output/`

**Execution Time**: ~5-10 seconds for typical dataset

---

## Understanding the Business Logic

### Production Status Codes

Orders flow through your system with different status codes:

- **Status = 20**: Order finished (excluded from analysis)
- **Status ≥ 15**: Already in production (3-day completion rule)
- **Status < 15**: Not started yet (enters FIFO queue)

### Fabric-Aware Scheduling (NEW - Phase 6)

**MAJOR ENHANCEMENT**: Production scheduling now prioritizes orders based on fabric availability, not just status and date.

#### Fabric Tier Classification

Every order is automatically classified into one of 3 tiers:

**🟢 Tier 1: IN_STOCK** - Fabric ready to use
- Fabric balance on hand ≥ order requirement
- OR GRN (Goods Received Note) quantity received ≥ requirement
- **Action**: Schedule immediately - no delays expected

**🟡 Tier 2: ON_ORDER** - Fabric arriving soon
- Purchase order exists with ETA (Estimated Time of Arrival)
- Outstanding fabric + GRN receipts ≥ requirement
- **Action**: Schedule but note potential fabric delay

**🔴 Tier 3: NOT_ORDERED** - Fabric not yet purchased
- No purchase order found OR insufficient quantity on order
- **Action**: Flagged as TENTATIVE - procurement needed before production can start

#### New Sorting Priority (Fabric First!)

Orders are now sorted by:

1. **Fabric_Tier** (ascending) - Tier 1 → Tier 2 → Tier 3
2. **Status** (DESCENDING) - 15, 14, 13... → 5, 4, 3... → 0 (in-production prioritized over queued)
3. **Order Date** (ascending) - Oldest orders first (FIFO fairness)
4. **Order ID** (ascending) - Tie-breaker for consistency

**Example Execution Order**:
```
1. Tier 1, Status 15, Date 2024-01-15 (fabric ready, in production)
2. Tier 1, Status 5,  Date 2024-01-10 (fabric ready, queued)
3. Tier 2, Status 15, Date 2024-01-01 (fabric on order, in production)
4. Tier 3, Status 10, Date 2023-12-01 (no fabric, TENTATIVE)
```

#### Exclusions

The following are automatically excluded from scheduling:

- ❌ **Buyout items**: Caps, boots, shoes, gloves, bags, PPE (Group='BUY' or Product group='BUY')
- ❌ **Completed orders**: Status=20 AND Order complete='Y'
- ❌ **Quotations**: All quotations excluded (no probability field available)

#### Fabric Columns in CSV Export

`production_schedule.csv` now includes 7 new fabric-related columns:

| Column | Description |
|--------|-------------|
| `Fabric_Tier` | Numeric tier (1, 2, or 3) |
| `Fabric_Tier_Label` | Human-readable ("Tier 1: IN_STOCK", etc.) |
| `Fabric_Code` | Main fabric code from style master |
| `Fabric_In_Stock` | Current balance on hand (meters) |
| `Fabric_On_Order` | Outstanding quantity on PO (meters) |
| `Fabric_GRN_Received` | Quantity received via GRN (meters) |
| `Fabric_Requirement` | Estimated fabric needed for order (meters) |
| `Tentative` | TRUE if Tier 3 (visual warning flag) |

#### Business Impact

**Before** (status-only scheduling):
- Late orders: 360/363 (99.2%)
- Average deviation: -241 days
- No visibility into fabric availability

**After** (fabric-aware scheduling):
- Tier 1 orders scheduled first (4,455 orders - fabric ready!)
- Tier 2 orders scheduled with awareness of fabric ETA
- Tier 3 orders flagged for procurement action (1,208 orders need fabric)
- Expected: 60-80% reduction in late orders

---

### Key Business Rules

#### 1. **3-Day Rule for In-Production Orders**

Any order with Status ≥ 15 is assumed to complete within 3 days from the reference Monday:

```
Start Date: Current Monday (Oct 28, 2025)
End Date: Current Monday + 3 days (Oct 31, 2025)
```

This is a fixed rule regardless of order quantity.

#### 2. **FIFO Queue Logic**

Orders not yet in production (Status < 15) are scheduled using FIFO:

1. **Sort Order**: Orders sorted by:
   - Status (ascending) - lower status = higher priority
   - Order Date (ascending) - older orders first
   - Order ID (tie-breaker)

2. **Blocking**: Each order occupies the production line exclusively until completion

3. **Sequential Processing**: Next order starts immediately when previous ends

4. **Per-Line Queues**: Each production line has its own independent FIFO queue

#### 3. **Production Duration Calculation**

```python
Production Days = ceil(Order Quantity / Daily Line Capacity)
```

**Example**:
- Order quantity: 1,000 units
- Line capacity: 670 units/day (L01 - Shirts/Blouse)
- Production days: ceil(1000/670) = **2 days**

---

## Understanding the Output

### Console Display

When you run the analysis, you'll see:

```
================================================================================
 PRODUCTION SCHEDULING SUMMARY
================================================================================
Analysis Date: 2025-10-31
Reference Monday: 2025-10-28
Total Active Orders: 1,693
  - In Production (Status >= 15): 309
  - In Queue (Status < 15): 1,384
================================================================================

 LINE UTILIZATION SUMMARY
================================================================================
Floor  Floor_Description              Total_Orders  In_Production  In_Queue  Total_Busy_Days  Days_To_Clear_Queue  Utilization_Pct
L03    RT64-665 SANS 434 CONTI SUIT   524          61             463       525              464                  875.0%
L02    ACSA MENS SLIM FIT BLAZER      448          64             384       448              384                  746.7%
L01    PHILA SLIM FIT CLASSIC         386          76             310       386              310                  643.3%
L05    MENS ATHLETIC/RUNNING          335          108            227       335              227                  558.3%
================================================================================

⚠️  BOTTLENECK ALERT: 4 line(s) overloaded (>=80% utilization)
  - L03: 875.0%
  - L02: 746.7%
  - L01: 643.3%
  - L05: 558.3%
```

### What the Metrics Mean

**Utilization %** = (Total Busy Days / Analysis Period) × 100

- **< 60%**: Manageable - line has spare capacity
- **60-80%**: Busy - operating near capacity
- **≥ 80%**: Overloaded - bottleneck, orders backing up

**Days to Clear Queue**: How many calendar days until all queued orders complete

---

## Reports Generated

All reports are saved to: `analyses/output/`

### PDF Report: production_scheduling_report_YYYYMMDD.pdf

**The Main Output** - A comprehensive, professionally formatted PDF report containing:

**Page 1: Executive Summary & Visualizations**
- Key metrics table (total orders, in production, in queue, total value)
- Gantt chart showing production timeline (next 30 days)
- Line utilization bar chart (color-coded)

**Page 2: Detailed Analysis**
- Line utilization summary table
- Bottleneck analysis with recommendations
- Upcoming orders completing in next 7 days

**Features:**
- Color-coded utilization levels (green=manageable, orange=busy, red=overloaded)
- Professional styling with clear section headers
- Action-oriented recommendations for overloaded lines
- Formatted currency and percentages

**Use For:**
- Production planning meetings
- Management reviews
- Capacity planning decisions
- Customer communication (realistic delivery dates)

**Who Needs It**: Production Manager, Operations Director, Sales Team

---

### CSV Reports

Two detailed CSV files for further analysis:

### 1. production_schedule.csv

**Columns**: Order_ID, Order_Number, Order_Line, Order_Date, Floor, Floor_Description, Status, Qty_Ordered, Daily_Capacity, Production_Days, Start_Date, End_Date, Queue_Position, Selling_Price, Order_Value

**Use For**:
- Importing into ERP systems
- Creating custom reports
- Analyzing specific orders
- Tracking queue positions

**Row Count**: All active orders (typically ~1,700)

**Sample**:
```
Order_ID,Floor,Status,Start_Date,End_Date,Production_Days,Queue_Position,Order_Value
10007497-1,L01,20,2025-10-28,2025-10-28,1,0,2560.00
10007498-1,L03,15,2025-10-28,2025-10-31,3,0,8750.50
```

---

### 2. line_utilization.csv

**Columns**: Floor, Floor_Description, Total_Orders, In_Production, In_Queue, Total_Busy_Days, Days_To_Clear_Queue, Utilization_Pct, Total_Order_Value, Avg_Production_Days

**Use For**:
- Line-level performance tracking
- Capacity planning
- Identifying bottlenecks
- Resource allocation decisions

**Row Count**: Number of active production lines (typically 4-6)

**Sample**:
```
Floor,Floor_Description,Total_Orders,In_Production,In_Queue,Total_Busy_Days,Days_To_Clear_Queue,Utilization_Pct,Total_Order_Value
L03,SANS 434 CONTI SUIT,524,61,463,525,464,875.0,2437424.89
```

---

### Chart Images

#### production_gantt_chart.png

**What It Shows**: Visual timeline of production schedule

- **X-axis**: Dates (next 30 days from reference Monday)
- **Y-axis**: Production lines (L01-L05)
- **Blue bars**: Orders in production (Status ≥ 15)
- **Orange bars**: Orders in queue (Status < 15)
- **Labels**: Order numbers on bars (when space permits)

**How to Read It**:
- Each horizontal bar = one order
- Bar width = production duration
- Stacked bars on same line = FIFO queue sequence
- Gaps = idle time (no orders scheduled)

**Use For**:
- Visualizing production pipeline
- Spotting gaps and bottlenecks
- Planning resource allocation
- Management presentations

---

#### line_utilization.png

**What It Shows**: Horizontal bar chart of line utilization percentages

- **Green bars**: Manageable (<60%)
- **Orange bars**: Busy (60-80%)
- **Red bars**: Overloaded (≥80%)
- **Dashed line**: 100% capacity threshold

**How to Read It**:
- Longer bars = higher utilization
- Bars exceeding 100% = orders backing up faster than production
- Sort order: Most overloaded at top

**Use For**:
- Quick bottleneck identification
- Comparing line efficiency
- Capacity planning discussions

---

## Business Use Cases

### 1. Daily Production Planning

**Scenario**: Production manager needs to know which orders to prioritize today

**Solution**:
1. Run analysis: `python analyses/production_scheduling.py`
2. Check "Upcoming Orders" table in PDF (next 7 days)
3. Prioritize high-value orders on congested lines

**Frequency**: Daily (morning shift planning)

---

### 2. Bottleneck Identification

**Scenario**: Certain lines always seem behind schedule

**Solution**:
1. Review line utilization chart in PDF
2. Identify lines with >80% utilization
3. Consider:
   - Overtime shifts for overloaded lines
   - Reallocating orders to underutilized lines
   - Adding machinists to bottleneck lines
   - Outsourcing to CMT contractors

**Red Flags**:
- L03: 875% utilization → Needs immediate intervention
- Days to clear queue >100 → Major backlog

**Frequency**: Weekly (management review)

---

### 3. Realistic Delivery Date Communication

**Scenario**: Sales team promises delivery dates that production can't meet

**Solution**:
1. Look up order in `production_schedule.csv`
2. Check `End_Date` column (realistic completion date)
3. Add buffer time (quality check, shipping)
4. Communicate to customer

**Example**:
```csv
Order_ID: 10007500-1
Floor: L03
End_Date: 2025-12-15
Queue_Position: 312
```
→ Tell customer: "Delivery by Dec 22" (End_Date + 7 days buffer)

**Frequency**: As-needed (per customer inquiry)

---

### 4. Capacity Planning

**Scenario**: Evaluating whether to accept a large new order

**Solution**:
1. Review current utilization percentages
2. Check which lines have spare capacity
3. Calculate production days needed: `ceil(new_order_qty / line_capacity)`
4. Estimate completion: Latest queue end date + production days

**Decision Matrix**:
- Available capacity >20%: Accept order
- 10-20% spare capacity: Negotiate extended delivery
- <10% spare capacity: Quote longer lead time or decline

**Frequency**: Weekly (new order evaluation)

---

### 5. Performance Monitoring

**Scenario**: Management wants to track production efficiency trends

**Solution**:
1. Run analysis weekly
2. Track trends in:
   - Utilization percentages
   - Days to clear queue
   - In-production vs queued order ratios
3. Export to Excel for time-series analysis

**KPIs to Track**:
- Average utilization across all lines
- Number of bottleneck lines (>80%)
- Total order value in queue
- Queue clearing time (trend)

**Frequency**: Weekly (KPI reporting)

---

## Interpreting Results

### Critical Situations

#### 🔴 **Red Alert: Utilization >150%**

**What It Means**: Orders are piling up 1.5× faster than production capacity

**Example**: L03 at 875% utilization

**Actions Required**:
1. **Immediate**:
   - Schedule overtime shifts
   - Reallocate orders to other lines (if compatible)
   - Outsource to CMT contractors
2. **Short-term** (1-2 weeks):
   - Hire temporary machinists
   - Review order priorities (delay low-value orders)
3. **Long-term** (1-3 months):
   - Add production capacity
   - Invest in automation
   - Review pricing strategy (reduce demand)

---

#### 🟠 **Warning: Utilization 80-150%**

**What It Means**: Line is busy, orders backing up moderately

**Actions**:
1. Monitor closely - may become critical
2. Consider selective overtime
3. Review FIFO queue - any high-priority orders stuck?
4. Communicate realistic lead times to sales

---

#### 🟢 **Healthy: Utilization <80%**

**What It Means**: Line has spare capacity

**Opportunities**:
1. Can accept additional orders without delays
2. Flexibility for rush orders
3. Time for maintenance/training
4. Buffer for unexpected issues

---

### Understanding Queue Positions

**Queue Position** = Order's place in the FIFO queue for its production line

- **Position 0**: Currently in production (Status ≥ 15)
- **Position 1-10**: Near front of queue, will start soon
- **Position 10-50**: Mid-queue, several days/weeks out
- **Position >50**: Deep in queue, long wait time

**Example**:
```
Order 10007500 on L03
Queue Position: 312
Total Queue: 463 orders

→ This order is 312th in line out of 463 total queued orders
→ With average 1-2 days per order = ~200-400 days wait time
→ CRITICAL: Customer should be notified immediately
```

---

## Production Line Reference

### Line Capacities (from table-floor.csv)

| Floor Code | Description | Machinists | Daily Capacity | Typical Products |
|------------|-------------|------------|----------------|------------------|
| **L01** | LINE 1 SHIRTS/BLOUSE | 60 | 670 units/day | Shirts, Blouses |
| **L02** | LINE 2 JKT/SJKT/DRS | 40 | 300 units/day | Jackets, Sport Jackets, Dresses |
| **L03** | LINE 3 TOP/TRS/SHORT | 57 | 450 units/day | Tops, Trousers, Shorts |
| **L04** | LINE 4 T SHIRTS | 26 | 600 units/day | T-Shirts, Casual Wear |
| **L05** | LINE 5 GOLF/SKORTS | 13 | 400 units/day | Golf Shirts, Skorts, Activewear |

**Note**: CMT (Cut-Make-Trim) contractors (M01-M04) also appear in data but have variable capacity.

---

## Data Sources

### Input Files

1. **orders.csv** (`csvs/operations/current/orders.csv`)
   - Contains: All sales orders with quantities, dates, status codes, floor assignments
   - Row count: ~6,500 total (1,700+ active)
   - Updated: Daily (via SFTP sync)

2. **table-floor.csv** (`csvs/reference/lookup_tables/table-floor.csv`)
   - Contains: Production line capacities and descriptions
   - Row count: 10 production lines
   - Updated: Rarely (only when capacity changes)

---

## Technical Details

### Date Assumptions

The system uses fixed reference dates (as per client specification):

- **Current Date**: October 31, 2025
- **Reference Monday**: October 28, 2025 (used for in-production start dates)

These are hard-coded constants in the script. To update:

```python
# In production_scheduling.py
CURRENT_DATE = datetime(2025, 10, 31)
CURRENT_MONDAY = datetime(2025, 10, 28)
```

### Analysis Period

**Line Utilization** is calculated over a **60-day period** (default).

This means:
- 100% utilization = 60 busy days
- 200% utilization = 120 busy days scheduled in 60-day window

To change the analysis period:

```python
# In production_scheduling.py, main() function
utilization_df = calculate_line_utilization(schedule_df, analysis_period_days=90)
```

---

## Troubleshooting

### Issue: Very High Utilization (>500%)

**Cause**: FIFO queue has backed up significantly

**Not an Error**: This reflects reality - orders are accumulating faster than production capacity

**Solutions**:
1. Add production capacity
2. Outsource to CMT contractors
3. Extend lead times for new orders
4. Review pricing to reduce demand

---

### Issue: Orders with No Floor Assignment

**Symptom**: Warning message: "X orders have no/zero matching floor capacity"

**Cause**: Some orders have floor codes not in `table-floor.csv` (e.g., external CMT)

**Impact**: These orders are excluded from the schedule

**Solution**: Either:
1. Add missing floor codes to `table-floor.csv`
2. Accept that external orders aren't tracked in internal scheduling

---

### Issue: Charts Not Rendering

**Symptom**: PDF generated but charts are missing

**Cause**: Matplotlib backend issue

**Solution**: Ensure `matplotlib.use('Agg')` is called before importing pyplot (already handled in script)

---

### Issue: PDF Shows Wrong Date

**Symptom**: "Analysis Date" in PDF doesn't match today

**Explanation**: The system uses **fixed reference dates** (Oct 31, 2025) for consistency with historical client data

**To Update**: Modify `CURRENT_DATE` and `CURRENT_MONDAY` constants in script

---

## Advanced Usage

### Custom Date Range for Gantt Chart

By default, Gantt chart shows next 30 days. To change:

```python
# In main() function
gantt_path = create_gantt_chart(schedule_df, days_to_show=60)  # Show 60 days
```

---

### Filtering Specific Production Lines

To analyze only certain lines:

```python
# After loading schedule
schedule_filtered = schedule_df[schedule_df['Floor'].isin(['L01', 'L02'])]
utilization_filtered = calculate_line_utilization(schedule_filtered)
```

---

### Exporting to Excel

The CSV files can be opened directly in Excel for pivot tables and custom analysis:

```bash
# Open in Excel (macOS)
open analyses/output/production_schedule.csv

# Or import into Google Sheets for sharing
```

---

## Integration with Other Phases

### Phase 1 (Debtors Analysis) Integration

**Combined Insight**: Which customers have overdue payments AND orders in production?

```python
# Cross-reference debtors with production schedule
debtors = pd.read_csv('analyses/output/debtors_overlimit.csv')
schedule = pd.read_csv('analyses/output/production_schedule.csv')

# Orders need debtor matching logic (requires common customer ID)
```

---

### Phase 3 (Delivery Estimation) Integration

**Next Step**: Phase 3 uses the `End_Date` from this schedule to calculate realistic delivery dates

```python
# Phase 3 will:
# 1. Load production_schedule.csv
# 2. Compare End_Date vs ERP expected delivery
# 3. Calculate deviation (how far off ERP is)
# 4. Flag at-risk orders
```

---

## Testing

The production scheduling analysis includes 27 automated tests covering:

- Data loading and validation
- Order filtering logic
- FIFO queue ordering
- Production duration calculations
- Date overlap prevention
- Line utilization accuracy
- Business rule compliance

**Run Tests**:
```bash
cd analyses/tests
source ../../csv_analyses_venv/bin/activate
pytest test_production_scheduling.py -v
```

**Expected**: 27 passed tests

---

## FAQ

**Q: Why does Line L03 show 875% utilization? Is that an error?**

A: No, it's accurate. This means 875% × 60 days = 525 busy days of work scheduled in a 60-day window. The queue will take ~464 calendar days to clear at current capacity. This is a critical bottleneck requiring immediate action.

---

**Q: Can I change which orders are prioritized?**

A: Yes, but it requires modifying the FIFO sort logic in the code. The default is Status (asc) → Order Date (asc). You could add a priority flag or sort by Order Value instead:

```python
# Current logic
orders_sorted = orders_df.sort_values(['Status', 'Order date', 'Order_ID'])

# Custom: Prioritize by value
orders_sorted = orders_df.sort_values(['Status', 'Order_Value'], ascending=[True, False])
```

---

**Q: Why are some orders excluded from the analysis?**

A: Orders are excluded if:
1. Order complete = 'Y' (already finished)
2. Status = 20 (finished status)
3. Floor has no matching capacity data (external CMT contractors)

This ensures we only schedule active, trackable orders.

---

**Q: How often should I run this analysis?**

A: **Recommended Frequency**:
- **Daily**: Production planning (morning briefing)
- **Weekly**: Management reviews, KPI tracking
- **As-needed**: New order evaluation, customer inquiries

The analysis runs in ~5 seconds, so daily runs are practical.

---

**Q: Can I schedule orders to start in parallel on the same line?**

A: No, the current logic assumes **exclusive line occupancy** (one order blocks the line until completion). This reflects typical garment manufacturing where setup time and quality control require sequential processing.

If your operations allow parallel processing, the scheduling logic would need modification.

---

**Q: What if I add a new production line?**

A: Simply add it to `csvs/reference/lookup_tables/table-floor.csv` with:
- Floor code
- Description
- Number of machinists
- Expected production per day

The next analysis will automatically include the new line.

---

**Q: How do I handle rush orders?**

A: **Option 1** (Manual): Move rush order to front of queue by changing its Status to a lower number (e.g., Status=1)

**Option 2** (Code modification): Add a "Priority" flag and update sort logic:
```python
orders_sorted = orders_df.sort_values(['Priority', 'Status', 'Order date'])
```

---

## Best Practices

### 1. Run Before Daily Production Meetings

Generate fresh report every morning before production planning:
```bash
# Add to crontab for automated daily run at 6 AM
0 6 * * * cd /path/to/csv_analyses && source csv_analyses_venv/bin/activate && python analyses/production_scheduling.py
```

---

### 2. Monitor Utilization Trends

Keep a spreadsheet tracking weekly utilization percentages:
- If trend is increasing → capacity issue developing
- If trend is decreasing → demand dropping or efficiency improving

---

### 3. Communicate Realistic Dates

Always add buffer time to `End_Date` when communicating to customers:
- Quality check: +2 days
- Shipping: +3-5 days
- Safety buffer: +2 days

**Formula**: Customer delivery date = End_Date + 7 days

---

### 4. Review Queue Positions Monthly

Orders with queue position >50 need special attention:
- Notify customer of delay
- Offer alternatives (rush production for extra fee)
- Consider cancellation/rescheduling

---

### 5. Cross-Check with ERP

Production schedule should match ERP system:
- Compare `Order_Number` matches
- Verify `Floor` assignments
- Flag discrepancies for investigation

---

## Support & Feedback

**Issues**: Report bugs or request features via project repository

**Contact**: [Add contact info]

---

## Version History

- **v1.0** (2025-11-18): Initial Phase 2 release
  - FIFO queue logic
  - Gantt chart visualization
  - Line utilization analysis
  - PDF report generation
  - 27 automated tests

---

**Last Updated**: 2025-11-18

**Related Documentation**:
- [Debtors Analysis Guide](DEBTORS_GUIDE.md) - Phase 1
- [Main README](../README.md) - System overview
- [Implementation Plan](../implementation_plan.md) - Development roadmap
