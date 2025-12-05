# How Estimated Delivery Dates are Calculated

**Time Clothing Business Intelligence System**
**For: Daily Delivery Report (Critical Orders Pipeline)**

---

## Overview

The **Estimated Delivery Date** shown in your daily delivery report is calculated using real-time production data and floor capacity to give you a realistic forecast of when each order will actually be completed.

Unlike the ERP delivery date (which is set when the order is created), the estimated delivery date accounts for:
- Current production queue position
- Available floor capacity
- Orders already in production
- Working days and holidays

---

## The Calculation Process

### Step 1: Determine Production Start Date

Each order gets a production start date based on:

**For orders already in production (Status ≥ 15):**
- Start date = Today (order is currently being worked on)

**For orders in the queue (Status < 15):**
- Start date = When the order reaches the front of the queue
- Queue position determined by:
  1. Order status (lower status = earlier in queue)
  2. Order date (older orders = higher priority)
  3. Order ID (for orders with same status and date)

### Step 2: Calculate Production Time Required (UPDATED Nov 2024)

The system calculates production time using **fractional duration tracking** to avoid cumulative rounding errors:

```
Fractional Duration = Quantity Ordered ÷ Floor Daily Capacity (NO ROUNDING)
```

**Key Innovation: Cumulative Fractional Time Tracking**

Instead of rounding each order individually, the system:
1. Calculates exact fractional time for each order (keeps decimals)
2. Tracks cumulative production time across all orders on each floor
3. Only rounds the final delivery date for user display

**Why This Matters:**

**OLD METHOD (Per-Order Rounding - INCORRECT):**
- Order 1: 6 units ÷ 450 capacity = 0.013 days → rounds to **1 day**
- Order 2: 6 units ÷ 450 capacity = 0.013 days → rounds to **1 day**
- Order 3: 6 units ÷ 450 capacity = 0.013 days → rounds to **1 day**
- **500 similar orders** = **500 days** ❌ (massively inflated!)

**NEW METHOD (Cumulative Fractional - CORRECT):**
- Order 1: 6 units ÷ 450 capacity = 0.013 days (starts at 0.000, ends at 0.013)
- Order 2: 6 units ÷ 450 capacity = 0.013 days (starts at 0.013, ends at 0.026)
- Order 3: 6 units ÷ 450 capacity = 0.013 days (starts at 0.026, ends at 0.039)
- **500 similar orders** = **6.5 days total** ✅ (accurate!)

**Example with Larger Orders:**
- Order quantity: 437 units
- Floor capacity: 450 units/day
- Fractional duration: 437 ÷ 450 = **0.971 days** (exact)
- Display: Shows as **1 day** in reports (rounded for readability)

### Step 3: Calculate Estimated Delivery Date

```
Cumulative Time = Sum of all fractional durations for orders ahead in queue
Estimated Delivery = Start Date + ceil(Cumulative Time)
```

The system:
- Tracks fractional time internally for accuracy
- Rounds only the final delivery date for display
- Uses working days calendar (skips weekends/holidays)
- Ensures realistic scheduling without cumulative rounding inflation

---

## Understanding the Deviation

**Deviation = Estimated Delivery - ERP Due Date**

**Example from your report (UPDATED with Fractional Duration Fix - Nov 2024):**

| Order | ERP Due Date | Est. Delivery | Deviation | Meaning |
|-------|--------------|---------------|-----------|---------|
| 10008477 | 05/12/25 | 02/01/26 | -28d | Order will be 28 days late |
| 10008474 | 05/12/25 | 30/12/25 | -25d | Order will be 25 days late |
| 10008446 | 05/12/25 | 15/12/25 | -10d | Order will be 10 days late |

**Negative deviations** mean the order will deliver **later** than promised.
**Positive deviations** mean the order will deliver **earlier** than promised.

**IMPORTANT NOTE:** Before the fractional duration fix (Nov 2024), deviations showed -500+ days due to cumulative rounding errors that artificially inflated production timelines. After implementing fractional time tracking, deviations are now realistic (typically -28 days or less), accurately reflecting true production capacity and queue status.

---

## Why Deviations Occur

Large deviations happen when:

1. **Queue Backlog**: Many orders ahead in the queue push back start dates
2. **Capacity Constraints**: Floor is overbooked with more work than capacity
3. **Old Orders**: Orders that have been in the system for a long time
4. **Unrealistic ERP Dates**: Original due dates set before production capacity was considered

---

## Traffic Light Status

The report uses colored status indicators to prioritize action:

| Status | Criteria | Action Required |
|--------|----------|----------------|
| 🔴 **Red** | Late >10 days **OR** No PO <3 weeks | **Urgent**: Contact customer immediately |
| 🟡 **Amber** | Late 5-10 days **OR** PO missing >3 weeks | **Monitor**: Watch closely, may need customer contact |
| 🟢 **Green** | On track (within 5 days) **AND** PO present | **Normal**: No immediate action needed |

---

## Key Factors Affecting Delivery Dates

### 1. Floor Capacity

Each production floor has a maximum daily capacity:

| Floor | Capacity (units/day) | Description |
|-------|---------------------|-------------|
| L03 | 450 | RT64-665 SANS 434 CONTI SUIT S |
| L02 | 300 | ACSA MENS COAT MENS DOUBLE BRE |
| L05 | 400 | ADT STANDARD GOLFER-SET IN SLE |
| L01 | 670 | LOUNGE SHIRT L/S RC COLLAR |

If a floor is overbooked, orders take longer to complete.

### 2. Queue Position (FIFO Rule)

Orders are processed in **First In, First Out (FIFO)** order:
- Oldest orders (by order date) get priority
- Orders with lower status numbers go first
- Orders already in production (Status ≥ 15) start immediately

### 3. Order Quantity (with Fractional Duration Tracking)

The system uses fractional time to accurately schedule orders:
- 6 units on Floor L03 (450/day) = 0.013 fractional days (displays as 1 day)
- 437 units on Floor L03 (450/day) = 0.971 fractional days (displays as 1 day)
- 1,000 units on Floor L03 (450/day) = 2.222 fractional days (displays as 3 days)

**Key Point:** Fractional durations accumulate accurately across all orders, preventing the cumulative rounding error that previously inflated schedules by 500+ days.

---

## How to Use This Information

### For Daily Morning Meetings:

1. **Review Red Status Orders**
   - These customers need immediate contact
   - Update them on realistic delivery expectations
   - Consider expediting if critical

2. **Check Production Capacity Dashboard (Page 2)**
   - Identifies bottleneck floors
   - Shows when floors will "run dry" (no work left)
   - Helps decide when to outsource or add shifts

3. **Plan Customer Communications**
   - Use estimated delivery dates for customer updates
   - Proactively manage expectations
   - Prioritize orders with missing purchase orders

### For Production Planning:

1. **Identify Capacity Issues**
   - Floors with >100% utilization need immediate action
   - Consider outsourcing or adding shifts
   - Rebalance work across floors if possible

2. **Monitor Queue Health**
   - Orders in queue >14 days (FIFO >14d flag) indicate backlog
   - May need to increase capacity or reject new orders temporarily

3. **Forecast Future Capacity**
   - "Days until dry" shows when each floor needs new orders
   - Helps balance new order intake with production capacity

---

## Example: Reading Your Report

**Order 10008477 (UPDATED Example with Fractional Duration Fix):**

```
Order #: 10008477
Customer: SOUTH AFRICAN REVENUE SERVICES
Style: RTG1675RPLDM
Qty: 6 units
ERP Due: 05/12/25
Est. Delivery: 02/01/26
Deviation: -28d
PO: ✓ (Present)
Status: 🔴 Red (Late >10 days)
```

**What this means:**
1. Order was promised for **5 December 2025**
2. Realistic delivery estimate: **2 January 2026**
3. Order is **28 days late** relative to original promise
4. Purchase order is on file (✓)
5. **Action**: Contact customer to manage expectations

**Why the delay (now realistic)?**
- Floor has moderate backlog (realistic capacity utilization)
- Small orders ahead in queue accumulate fractionally
- Total queue clears in ~28 days (not 495 days!)

**Before Fractional Fix (Old Report):** This same order showed -592 days deviation due to rounding every small order to 1 full day, creating artificial 975% capacity overload. **After Fix:** Accurate 28-day deviation reflecting true production reality.

---

## Improving Delivery Performance

### Short-term Actions:
1. Outsource work from overbooked floors
2. Add extra shifts on critical production lines
3. Expedite high-priority customer orders
4. Contact customers with realistic updated delivery dates

### Long-term Actions:
1. Set more realistic ERP delivery dates based on current capacity
2. Balance order intake with production capacity
3. Monitor capacity dashboard daily to avoid queue buildup
4. Consider expanding capacity on bottleneck floors

---

## Questions?

If you have questions about specific orders or want to understand why particular delivery dates are estimated as shown, please ask. The system uses your actual production data, so the estimates reflect real-world capacity and queue positions.

**Remember:** These are realistic estimates based on current conditions. They help you:
- Manage customer expectations proactively
- Identify production bottlenecks
- Make informed capacity planning decisions
- Prioritize urgent orders for customer communication

---

**Document Version**: 2.0 (Fractional Duration Fix)
**Last Updated**: November 25, 2024
**Report**: Daily Delivery Report (Critical Orders Pipeline)
**Major Update**: Implemented cumulative fractional time tracking to eliminate per-order rounding errors
