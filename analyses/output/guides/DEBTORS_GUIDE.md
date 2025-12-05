# Debtors Analysis Guide
## Phase 1: Credit Risk & Accounts Receivable Management

---

## Table of Contents

1. [Overview](#overview)
2. [How to Run the Analysis](#how-to-run-the-analysis)
3. [Understanding the Output](#understanding-the-output)
4. [Risk Categories Explained](#risk-categories-explained)
5. [CSV Reports Generated](#csv-reports-generated)
6. [Business Use Cases](#business-use-cases)
7. [Key Metrics & Interpretation](#key-metrics--interpretation)
8. [Running Tests](#running-tests)
9. [Troubleshooting](#troubleshooting)

---

## Overview

The **Debtors Analysis System** is an automated credit risk assessment tool that analyzes your accounts receivable to identify:

- 🚨 **Critical Risk**: Customers exceeding their credit limits
- ⚠️ **Warning Zone**: Customers approaching their limits (90-100%)
- ✅ **Healthy Accounts**: Customers within normal limits
- ❓ **Policy Gaps**: Accounts with balances but no credit limits set

### What Problems Does This Solve?

1. **Credit Risk Management**: Immediately identify which customers pose a financial risk
2. **Cash Flow Optimization**: Understand payment patterns and aging
3. **Policy Compliance**: Find accounts missing formal credit limits
4. **Proactive Management**: Catch issues before they become write-offs

---

## How to Run the Analysis

### Prerequisites

- Python 3.11+
- Virtual environment activated
- Debtors master file in `csvs/reference/master_data/debtors_master_file_listing.csv`

### Quick Start

```bash
# Navigate to project root
cd /Users/ekowduker/ml/LLMs/time_clothing/csv_analyses

# Activate virtual environment
source csv_analyses_venv/bin/activate

# Run the analysis
python analyses/debtors_analysis.py
```

### What Happens When You Run It

1. **Loads Data**: Reads your debtors master file (~1,000+ customer records)
2. **Calculates Metrics**: Computes credit utilization percentages
3. **Classifies Risk**: Categorizes each account by risk level
4. **Generates Reports**: Creates 5 CSV files and console tables
5. **Creates Visualizations**: Generates pie chart and bar chart
6. **Produces PDF**: Beautiful comprehensive PDF report with charts and tables
7. **Saves Output**: All reports saved to `analyses/output/`

**Execution Time**: ~3-5 seconds for typical dataset

---

## Understanding the Output

### Console Display

When you run the analysis, you'll see **5 formatted tables** in your terminal:

#### 1. Top 10 Customers by Balance

**Purpose**: Identify your largest outstanding accounts

**What You'll See**:
```
Account number  Alpha code   Balance   Credit_Limit  Credit_Used_Pct  Risk_Category
   [ACCT001]    [8-CHAR]    [AMOUNT]    [AMOUNT]        [XX.XX%]      [CATEGORY]
   [ACCT002]    [8-CHAR]    [AMOUNT]    [AMOUNT]        [XX.XX%]      [CATEGORY]
   ...
```

**How to Read It**:
- **First row** = Your largest debtor (highest outstanding balance)
- **Balance** = Total amount customer currently owes you
- **Credit_Limit** = Maximum credit you've authorized
- **Credit_Used_Pct** = Balance ÷ Credit_Limit × 100
- **Risk_Category** = Automatic risk classification

**Action Items**:
- Review top 3 accounts weekly
- Focus collections on high-balance, high-risk accounts
- Consider credit limit adjustments for top customers

---

#### 2. Over-Limit Accounts (CRITICAL RISK)

**Purpose**: Identify customers who have exceeded their authorized credit

**What You'll See**:
```
The system lists all accounts where Credit_Used_Pct > 100%
```

**Risk Indicators**:
- **100-150%**: Moderately over limit - immediate follow-up needed
- **150-250%**: Significantly over limit - urgent collections action
- **250%+**: Severely over limit - consider legal action or write-off

**Action Items**:
- **Immediate**: Contact all over-limit accounts
- **Daily**: Review this report for new entries
- **Policy**: Stop extending credit until they're back within limits
- **Consider**: Payment plans, partial payments, credit revocation

---

#### 3. Near-Limit Accounts (WARNING - 90-100%)

**Purpose**: Catch potential problems before they become critical

**What You'll See**:
```
Accounts at 90-100% utilization
```

**What This Means**:
- Customer is approaching their maximum approved credit
- Small additional orders could push them over limit
- May indicate cash flow issues on customer's side

**Action Items**:
- **Weekly**: Review this list
- **Proactive**: Contact customers about payment acceleration
- **Consider**: Credit limit increases for good payment history
- **Monitor**: Watch for orders that would push them over limit

---

#### 4. Accounts with Balance but No Credit Limit

**Purpose**: Identify policy compliance gaps

**What You'll See**:
```
All accounts showing:
- Balance > 0 (customer owes money)
- Credit_Limit = 0 or blank (no formal limit set)
```

**Why This Matters**:
- **Risk Exposure**: You don't know your maximum risk per customer
- **Policy Gap**: Credit department hasn't formalized limits
- **Legal Risk**: Harder to enforce payment without formal terms

**Action Items**:
- **Monthly**: Credit committee review
- **Prioritize**: Set limits for accounts with balances >R100,000
- **Document**: Create formal credit applications for these accounts
- **Policy**: Don't extend further credit until limits are established

---

#### 5. Aging Statistics

**Purpose**: Understand overall payment behavior

**What You'll See**:
```
  Mean:     XX.X days    (Average days customers take to pay)
  Median:   XX.X days    (Middle value - half faster, half slower)
  Min:      XX days      (Fastest payer)
  Max:      XXX days     (Slowest payer)
```

**How to Interpret**:

| Metric | Industry Benchmark | What It Means |
|--------|-------------------|---------------|
| **Mean** | ~45 days | If higher: cash flow delayed; If lower: excellent collections |
| **Median** | ~40 days | Less affected by extreme outliers than mean |
| **Min** | 7-14 days | Shows your best customer payment behavior |
| **Max** | 90-120 days | Anything >120 days is concerning |

**Action Items**:
- **If Mean > 60 days**: Implement payment reminders at 30, 45, 60 days
- **If Max > 120 days**: Review slowest payers for potential write-offs
- **Benchmarking**: Track this monthly to see if collections improve
- **Incentives**: Consider early payment discounts (e.g., 2% if paid in 30 days)

---

## Risk Categories Explained

The system automatically classifies every customer into one of **4 categories**:

### Category 1: Over Limit 🚨

| Criteria | Balance > 100% of Credit Limit |
|----------|-------------------------------|
| **Risk Level** | CRITICAL |
| **Typical Count** | 5-15 accounts |
| **Action Timeline** | Immediate (same day) |
| **Owner** | Collections Manager |

**What To Do**:
1. Contact customer immediately via phone (not email)
2. Request partial payment to bring account within limits
3. Hold all pending orders until account is compliant
4. Escalate to legal if no response within 7 days

---

### Category 2: Near Limit ⚠️

| Criteria | Balance between 90-100% of Credit Limit |
|----------|----------------------------------------|
| **Risk Level** | WARNING |
| **Typical Count** | 10-20 accounts |
| **Action Timeline** | Within 3 days |
| **Owner** | Credit Department |

**What To Do**:
1. Proactive phone call to customer
2. Discuss upcoming orders and payment plans
3. Consider increasing limit if payment history is excellent
4. Set reminder to review again in 2 weeks

---

### Category 3: Within Limit ✅

| Criteria | Balance < 90% of Credit Limit |
|----------|------------------------------|
| **Risk Level** | NORMAL |
| **Typical Count** | 900-1,000 accounts |
| **Action Timeline** | Routine monitoring |
| **Owner** | Automated reports |

**What To Do**:
1. Standard payment terms apply
2. Monitor monthly for trends
3. No special action required

---

### Category 4: No Credit Limit ❓

| Criteria | Credit Limit = 0 or NULL, and Balance > 0 |
|----------|-------------------------------------------|
| **Risk Level** | POLICY GAP |
| **Typical Count** | 30-50 accounts |
| **Action Timeline** | Within 30 days |
| **Owner** | Credit Committee |

**What To Do**:
1. Establish formal credit limit based on:
   - Customer's payment history
   - Financial strength (credit check)
   - Order volume and frequency
2. Document in customer master file
3. Get formal credit application signed

---

## Reports Generated

All reports are saved to: `analyses/output/`

### PDF Report: debtors_analysis_report_YYYYMMDD.pdf

**The Main Output** - A comprehensive, professionally formatted PDF report containing:

**Page 1: Executive Summary & Visualizations**
- Key metrics table (total debtors, outstanding balance, risk counts, aging)
- Risk category distribution pie chart (color-coded)
- Top 10 debtors horizontal bar chart (color-coded by risk)

**Page 2: Detailed Risk Analysis**
- Critical Risk Accounts table (over-limit customers)
- Warning Accounts table (near-limit 90-100%)
- Policy Gap section (no credit limits set)
- Payment Aging Analysis with industry benchmarks

**Features:**
- Color-coded risk categories (red=critical, orange=warning, green=safe, gray=no limit)
- Professional styling with clear section headers
- Formatted currency and percentages
- Industry benchmark comparisons
- Action-oriented recommendations

**Use For:**
- Board presentations and executive reports
- Monthly management reviews
- Credit committee meetings
- Sharing with finance team and stakeholders
- Professional documentation for audits

**Who Needs It**: Everyone! This is your primary output.

---

### CSV Reports

Five detailed CSV files for further analysis:

### 1. debtors_top10.csv

**Columns**: Account number, Alpha code, Name, Balance, Credit_Limit, Credit_Used_Pct, Risk_Category

**Use For**:
- Executive dashboards
- Weekly management reports
- Board presentations

**Who Needs It**: CFO, CEO, Collections Manager

---

### 2. debtors_overlimit.csv

**Columns**: Same as top10, filtered to Risk_Category = "Over Limit"

**Use For**:
- Daily collections target list
- Urgent action tracking
- Risk exposure reporting

**Who Needs It**: Collections Team (daily), Credit Manager (daily)

---

### 3. debtors_nearlimit.csv

**Columns**: Same as top10, filtered to Risk_Category = "Near Limit"

**Use For**:
- Proactive outreach list
- Credit limit review
- Early warning system

**Who Needs It**: Credit Department (weekly)

---

### 4. debtors_zerocredit.csv

**Columns**: Same as top10, filtered to accounts with no credit limits

**Use For**:
- Policy compliance audit
- Credit limit establishment project
- Risk exposure quantification

**Who Needs It**: Credit Committee (monthly), CFO (quarterly)

---

### 5. debtors_summary.csv

**Columns**: Metric, Value

**Contains**:
- Total Debtors
- Active Debtors (Balance > 0)
- Over-Limit Accounts (count)
- Near-Limit Accounts (count)
- Zero-Credit-Limit Accounts (count)
- Average Days to Pay

**Use For**:
- High-level KPI tracking
- Trend analysis (compare month-over-month)
- Board reports

**Who Needs It**: CFO, Board of Directors, Audit Committee

---

## Business Use Cases

### Use Case 1: Daily Collections Prioritization

**Scenario**: Collections team has 100+ accounts to follow up on

**Solution**:
```bash
# Run analysis
python analyses/debtors_analysis.py

# Open debtors_overlimit.csv
# Sort by Balance (descending)
# Start calling from top of list
```

**Result**: Focus on high-value, high-risk accounts first

---

### Use Case 2: Monthly Credit Limit Review

**Scenario**: Credit committee meets to review and adjust limits

**Solution**:
```bash
# Run analysis
python analyses/debtors_analysis.py

# Review three reports:
# 1. debtors_nearlimit.csv - customers needing increases
# 2. debtors_overlimit.csv - customers needing reductions
# 3. debtors_zerocredit.csv - customers needing initial limits
```

**Result**: Data-driven credit limit decisions

---

### Use Case 3: Cash Flow Forecasting

**Scenario**: CFO needs to predict when cash will be received

**Solution**:
```bash
# Run analysis
python analyses/debtors_analysis.py

# Review aging statistics
# Mean days to pay = average collection period
# Multiply total outstanding balance × (mean days / 30) = months of cash tied up
```

**Result**: Better cash flow planning

---

### Use Case 4: Year-End Audit Preparation

**Scenario**: Auditors request accounts receivable aging

**Solution**:
```bash
# Run analysis
python analyses/debtors_analysis.py

# Provide auditors with:
# - debtors_summary.csv (high-level metrics)
# - debtors_overlimit.csv (accounts requiring review)
# - Aging statistics
```

**Result**: Audit-ready documentation

---

## Key Metrics & Interpretation

### Credit Utilization Percentage

**Formula**: (Balance ÷ Credit Limit) × 100

**Interpretation**:
- **0-70%**: Excellent - customer has plenty of room
- **70-90%**: Good - normal business usage
- **90-100%**: Caution - monitor closely
- **100%+**: Critical - exceeded authorized limit

---

### Average Days to Pay

**Formula**: Sum(Days to Pay for all active customers) ÷ Count(Active Customers)

**Interpretation**:
- **30-45 days**: Industry standard, good cash flow
- **45-60 days**: Acceptable, but room for improvement
- **60-90 days**: Poor, cash flow impact, improve collections
- **90+ days**: Critical, significant cash flow issues

**Impact on Business**:
- Every 10 additional days delays ~R[X]M in cash (depends on monthly sales)
- Example: R20M/month revenue, 60-day average = R40M tied up in receivables

---

### Risk Account Percentage

**Formula**: (Over-Limit Accounts + Near-Limit Accounts) ÷ Total Active Accounts

**Interpretation**:
- **<5%**: Excellent credit management
- **5-10%**: Acceptable, monitor trends
- **10-15%**: Warning, improve collections processes
- **15%+**: Critical, urgent management intervention needed

---

## Running Tests

Want to verify the system is working correctly?

### Run the Full Test Suite

```bash
# From project root with venv activated
pytest analyses/tests/test_debtors_analysis.py -v
```

### What Gets Tested

- ✓ Data loading (29 tests total)
- ✓ Credit utilization calculations (handles zero limits, negative balances)
- ✓ Risk classification logic (correct thresholds at 90%, 100%)
- ✓ Report generation (sorting, filtering, top 10)
- ✓ Aging statistics (mean, median, min, max)
- ✓ Edge cases (missing data, null values, special characters)

**Expected Result**: All 29 tests should pass

**If Tests Fail**:
1. Check data file exists at: `csvs/reference/master_data/debtors_master_file_listing.csv`
2. Verify CSV has columns: Balance, Credit Limit, Average Days to Pay
3. Run with verbose output: `pytest -v -s` to see error details

---

## Troubleshooting

### Issue: "UnicodeDecodeError" when loading CSV

**Cause**: CSV contains special characters (accents, symbols)

**Solution**: Already handled automatically - script tries UTF-8 first, then falls back to latin-1 encoding

**Log Message**: `WARNING - UTF-8 encoding failed, trying latin-1`

---

### Issue: "FileNotFoundError: Debtors file not found"

**Cause**: CSV file not in expected location

**Solution**:
```bash
# Check if file exists
ls csvs/reference/master_data/debtors_master_file_listing.csv

# If missing, run SFTP sync to pull latest data
python sync_from_sftp.py
```

---

### Issue: No CSV files generated in `analyses/output/`

**Cause**: Script encountered error before report generation

**Solution**:
1. Check console output for error messages
2. Verify data loads successfully (see log: "Loaded X debtor records")
3. Run with Python directly to see full traceback:
   ```bash
   python analyses/debtors_analysis.py
   ```

---

### Issue: "No debtors with Balance > 0"

**Cause**: Data file has all zero balances or wrong column names

**Solution**:
1. Open CSV in Excel and verify Balance column has values
2. Check column names match exactly (case-sensitive)
3. Script auto-detects columns with 'balance' in the name (case-insensitive)

---

### Issue: Test failures on actual vs. expected metrics

**Cause**: Data has changed since tests were written

**Solution**: This is expected! Tests validate against specific data snapshots. As long as the logic is correct (check test names), you can update test expectations.

---

## Advanced Usage

### Running on Specific Date's Data

```bash
# If you have archived data from a specific date
cd csvs_archives
unzip csvs_archive_2025-11-15.zip
cd ..

# Run analysis on archived data
python analyses/debtors_analysis.py
```

### Comparing Month-Over-Month

```bash
# November analysis
python analyses/debtors_analysis.py
cp analyses/output/debtors_summary.csv ~/reports/november_summary.csv

# December analysis (after Dec SFTP sync)
python analyses/debtors_analysis.py
cp analyses/output/debtors_summary.csv ~/reports/december_summary.csv

# Compare in Excel to see trends
```

### Automating Daily Reports

```bash
# Add to crontab (Linux/Mac) to run daily at 8am
0 8 * * * cd /path/to/csv_analyses && source csv_analyses_venv/bin/activate && python analyses/debtors_analysis.py
```

---

## Next Steps

### For Finance Team

1. **Week 1**: Run analysis daily, review over-limit accounts
2. **Week 2**: Establish credit limits for zero-limit accounts
3. **Week 3**: Implement payment reminders for near-limit accounts
4. **Month 1**: Track aging statistics trend

### For Development

Phase 1 complete! Next phases:
- **Phase 2**: Production Scheduling (FIFO queue, Gantt charts)
- **Phase 3**: Delivery Estimation (deviation analysis)
- **Phase 4**: Integrated PDF Reports (combine all analyses)

---

## Support

**Questions about the analysis results?**
- Contact: Credit Manager / CFO

**Technical issues or bugs?**
- Check: Project [README.md](../README.md)
- Review: [ANALYSIS_GUIDE.md](ANALYSIS_GUIDE.md) for AI query system
- Logs: `analyses/output/` and `sftp_sync.log`

---

**Last Updated**: 2025-11-18
**Version**: 1.0.0 (Phase 1)
**Part of**: Time Clothing Business Intelligence System
