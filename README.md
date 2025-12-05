# Time Clothing CSV Data Organization System

Automated SFTP sync and file organization system for Time Clothing's business data. Downloads CSV files from an SFTP server and organizes them into a logical hierarchical folder structure for easier data analysis and reporting.

## Overview

This system automates the entire data pipeline from SFTP server to organized local storage:

```
SFTP Server → Download Files → Organize into Folders → Ready for Analysis
              (sync_from_sftp.py)  (automatic)
```

### What It Does

- **SFTP Sync**: Automatically downloads files from remote SFTP server
- **Archives**: Creates daily backups with 7-day rolling retention
- **Organizes**: Moves CSV files into a structured folder hierarchy
- **Validates**: Verifies downloads and warns about missing files
- **Logs**: Comprehensive logging to file and console
- **Reverses**: Can flatten the structure back to original state
- **Configures**: Uses JSON config for easy customization

### Key Features

- **Rolling Archives**: Automatic daily backups with 7-day retention (compressed ZIP)
- **Retry Logic**: Automatic reconnection with exponential backoff
- **SSH Key Support**: Secure authentication via SSH keys or passwords
- **Download Verification**: Checks file sizes after download
- **Progress Tracking**: Shows file sizes and download statistics
- **Error Recovery**: Continues even if some files fail
- **Auto-Cleanup**: Removes archives older than 7 days automatically

### Business Analysis Tools

Once data is synced, use these analysis systems:

- 📊 **[Debtors Analysis](analyses/DEBTORS_GUIDE.md)** (Phase 1 - Complete)
  - Credit risk categorization and monitoring
  - Collections prioritization and aging reports
  - Professional PDF reports with visualizations
  - CSV exports for executive dashboards

- 🏭 **[Production Scheduling](analyses/PRODUCTION_GUIDE.md)** (Phase 2 - Complete)
  - FIFO queue management with 3-day completion rule
  - Advanced visualizations: Backlog Overflow Timeline, Critical Path Heatmap, Capacity Dashboard
  - Line utilization analysis (500-800% capacity issues identified)
  - Next 7 Days Forecast with daily revenue rollup
  - Professional PDF reports with financial impact metrics

- 🔗 **[Cross-Domain Analysis](analyses/CROSS_DOMAIN_GUIDE.md)** (Phase 2a - Complete)
  - Integrates debtors and production data for comprehensive risk analysis
  - **6 Core Analyses**:
    1. Customer Creditworthiness vs Production Priority (R 444K at risk)
    2. Cash Flow Forecasting (60-day projections with risk adjustment)
    3. Customer Delivery Risk Score (805 high-risk orders identified)
    4. Revenue at Risk Analysis (81.9% of revenue at risk!)
    5. Customer LTV vs Production Allocation
    6. Payment Performance by Production Line (L02 best performer: 21-day avg payment)
  - Actionable insights: 422 critical orders requiring immediate attention
  - **Professional PDF Report** with executive dashboard and 6 visualizations
  - CSV exports for all 6 analyses + executive summary
  - Explanatory notes for complex analyses (cash flow, risk scoring)

- 📅 **[Delivery Date Estimation](analyses/DELIVERY_GUIDE.md)** (Phase 3 - Complete)
  - **ERP vs Reality Analysis**: Compares promised delivery dates against realistic production schedules
  - **Red Flag Classification**: 3 types of critical delivery risks (Late >10 days, FIFO >14 days, ERP missed)
  - **Current Findings**: 360/363 orders late (99.2%), -241 days average deviation, -550 days worst case
  - **Cash Flow Forecasting**: Invoice date projection based on realistic deliveries (37-day delay, 15% VAT)
  - **6 CSV Exports**: Full deviation analysis, top 20 worst, line summary, red flags, daily/monthly cashflow
  - **5 Visualizations**: Deviation histogram, line comparison, red flag breakdown, cashflow timeline, queue scatter
  - **Professional PDF Report** (6 pages): Executive summary, worst deviations, line performance, red flags, cashflow, recommendations
  - **42 Unit Tests**: Comprehensive test coverage with 100% pass rate

- 🤖 **[AI Query System](analyses/ANALYSIS_GUIDE.md)** - Natural language questions about your data

- 🤖 **[Conversational BI Assistant](conversational_agent.py)** (Phase 4 - Complete)
  - Natural language interface to all BI analyses
  - Intelligent tool routing based on user intent
  - Generate full PDF reports or get quick answers
  - Multi-turn conversations for complex requests
  - 6 integrated tools: debtors, production, cashflow, daily delivery, cleanup, ad-hoc queries
  - **Updated 2025-11-30**: Replaced delivery estimation with daily delivery report tool
  - Request "generate daily delivery report" for Phase 5 simplified morning meeting format

- 📋 **Daily Morning Meeting Reports** (Phase 5 - Complete)
  - **Simplified 2-page reports** designed for daily morning meetings
  - **Dynamic date handling** - always uses today's date (no hardcoding)
  - **Three streamlined reports**:
    1. **Daily Delivery Report** - Pipeline list + Production capacity dashboard (60-day forecast)
    2. **Daily Debtors Report** - Top 10 + Critical risk + Rating system (no credit limit customers)
    3. **Daily Cash Flow Report** - Top 20 CF exposure + Monthly revenue forecast
  - **Colored status cells** - Red/Yellow/Green/Gray traffic lights for instant visibility
  - **Actionable insights** - Customers to contact, orders needing POs, capacity bottlenecks
  - **Replaces Phase 2a/3 reports** - Simplified versions focused on daily decision-making
  - **Latest Updates (2025-11-30)**:
    - Critical orders now sorted by traffic light color (Red→Amber→Green) for priority visibility
    - Gantt chart labels show production days instead of order counts (visual consistency)
    - Improved font support (triangle symbol ▸ instead of emoji for "Dry in" indicator)
    - Integrated with conversational agent - request via "generate daily delivery report"

## Quick Start

### Prerequisites

- Python 3.11+
- CSV files exported from your ERP system

### Installation

```bash
# Clone or download this repository
cd csv_analyses

# Create virtual environment
python3 -m venv csv_analyses_venv

# Activate virtual environment
source csv_analyses_venv/bin/activate  # macOS/Linux
# OR
csv_analyses_venv\Scripts\activate     # Windows

# Install dependencies (when available)
pip install -r requirements.txt
```

### Basic Usage

**Primary Method: SFTP Sync (Recommended)**

```bash
# From project root
cd csv_analyses
source csv_analyses_venv/bin/activate

# Run SFTP sync - downloads and organizes automatically
python sync_from_sftp.py
```

This will:
1. Archive existing csvs/ directory to `csvs_archives/csvs_archive_YYYY-MM-DD.zip`
2. Delete archives older than 7 days
3. Connect to SFTP server (credentials from `.env`)
4. Download all files listed in `config.json`
5. Verify downloads
6. Organize files into folders
7. Log everything to `sftp_sync.log`

**Alternative: Manual Organization**

If you already have files locally:

```bash
# Organize existing files
python csvs/organise_time_clothing_files.py

# Flatten back to original structure (if needed)
python csvs/reset_to_flat.py
```

### Running Analysis & Report Generation

**Option 1: Conversational Agent (Recommended)**

Use the conversational BI assistant for natural language interaction:

```bash
# From project root
cd csv_analyses
source csv_analyses_venv/bin/activate

# Start the conversational agent
python conversational_agent.py
```

Example conversation:
```
👤 You: Generate a debtors analysis report
🤖 Assistant: [Generates full PDF report with visualizations and CSVs]

👤 You: How many orders are delayed?
🤖 Assistant: [Analyzes data and provides quick answer]

👤 You: Organize all the reports
🤖 Assistant: [Runs cleanup to organize output files]
```

**Option 2: Direct Script Execution**

Run analysis scripts directly:

```bash
# From project root
cd csv_analyses
source csv_analyses_venv/bin/activate

# DAILY WORKFLOW (for 3pm morning meetings after SFTP sync)
# IMPORTANT: Run Phase 2 first to generate production_schedule.csv (required dependency)
python analyses/production_scheduling.py   # Generate production schedule (prerequisite)

# Then run Phase 5 daily reports
python analyses/daily_delivery_report.py   # 2-page: Pipeline + Capacity dashboard
python analyses/daily_debtors_report.py    # 1-page: Top 10 + Critical risk + Ratings
python analyses/daily_cashflow_report.py   # 2-page: Top 20 CF + Monthly forecast

# Or run all in one command (after SFTP sync):
python analyses/production_scheduling.py && \
python analyses/daily_delivery_report.py && \
python analyses/daily_debtors_report.py && \
python analyses/daily_cashflow_report.py

# COMPREHENSIVE ANALYSIS (for weekly/monthly reviews)
python analyses/debtors_analysis.py
python analyses/production_scheduling.py
python analyses/cross_domain_analysis.py
python analyses/delivery_estimation.py

# Organize PDF reports into dedicated folder
python analyses/cleanup.py
```

**What cleanup.py does:**
- Copies all PDF reports from `analyses/output/` to `analyses/output/reports/`
- Copies documentation guides to `analyses/output/guides/`
- Shows file sizes for each report and guide
- Makes it easy to share complete analysis packages with clients
- Allows quick archiving by date
- Separates client-ready files from intermediate CSV/PNG files

After running cleanup.py, all your reports and documentation will be organized:
```
analyses/output/
├── reports/                          # PDF Reports
│   ├── debtors_analysis_report.pdf
│   ├── production_scheduling_report.pdf
│   ├── cross_domain_analysis_report.pdf
│   └── delivery_estimation_report.pdf
└── guides/                           # Documentation Guides
    ├── DEBTORS_GUIDE.md
    ├── PRODUCTION_GUIDE.md
    └── DELIVERY_GUIDE.md
```

## Folder Structure

After organization, your data will be structured as:

```
csvs/
├── reference/                    # Master data & lookup tables
│   ├── master_data/
│   │   ├── debtors_master_file_listing.csv     # Customer database (1,076 records)
│   │   ├── raw_materials.csv                   # Inventory (650 materials)
│   │   └── style_master_listing.csv            # Product catalog (3,292 styles)
│   └── lookup_tables/
│       ├── table-floor.csv                     # Production floors
│       ├── table-status.csv                    # Status codes
│       └── table-workdays.csv                  # Working calendar
│
├── operations/                   # Production & order management
│   ├── current/
│   │   ├── orders.csv                          # Active orders (6,403 records)
│   │   ├── cutsheet.csv                        # Production cuts (6,551 records)
│   │   └── tracking.csv                        # Production tracking (41,860 events)
│   └── history/
│       ├── consumption.csv                     # Material usage
│       ├── yearly_consumption.csv
│       ├── yearly_orders.csv
│       ├── yearly_recuts.csv
│       └── yearly_po_history.csv
│
├── finance/                      # Financial records
│   ├── costing/
│   │   └── yearly_bills_of_material.csv        # Product costing
│   ├── invoices_and_debtors/
│   │   └── yearly_invoices.csv                 # Customer invoicing
│   └── gl/
│       └── yearly_gl_expenses.csv              # General ledger
│
└── misc/                         # Other files
    └── some.zip
```

**Total**: 18 CSV files + 1 ZIP (~16.8MB, 138,988 CSV rows)

## Configuration

### SFTP Credentials (.env)

Create a `.env` file in the project root with your SFTP credentials:

```bash
# Required
SFTP_HOST=your.sftp.server.com
SFTP_USER=your_username

# Authentication (choose one)
SFTP_PASSWORD=your_password
# OR (more secure)
SFTP_KEY_PATH=/path/to/your/private/key

# Optional
SFTP_PORT=22
SFTP_REMOTE_DIR=.
```

**Security Note**: The `.env` file is gitignored and will not be committed to version control.

### File Organization (config.json)

The organization structure is defined in [config.json](config.json):

```json
{
  "reference": {
    "master_data": [
      "debtors_master_file_listing.csv",
      "raw_materials.csv",
      "style_master_listing.csv"
    ],
    "lookup_tables": [
      "table-floor.csv",
      "table-status.csv",
      "table-workdays.csv"
    ]
  },
  "operations": {
    "current": ["orders.csv", "cutsheet.csv", "tracking.csv"],
    "history": [
      "consumption.csv",
      "yearly_consumption.csv",
      "yearly_orders.csv",
      "yearly_recuts.csv",
      "yearly_po_history.csv"
    ]
  },
  "finance": {
    "costing": ["yearly_bills_of_material.csv"],
    "invoices_and_debtors": ["yearly_invoices.csv"],
    "gl": ["yearly_gl_expenses.csv"]
  },
  "misc": ["some.zip"]
}
```

### Adding New File Types

1. Edit [config.json](config.json)
2. Add your new category or file mapping
3. Run the SFTP sync script

Example:
```json
{
  "production": {
    "scheduling": ["production_schedule.csv"]
  }
}
```

### Factory Closures and Holidays (config/holidays_and_closures.json)

The system uses a dedicated JSON file to define factory closures that override the SFTP-synced `table-workdays.csv`. This ensures production scheduling accurately reflects planned shutdowns.

**File location**: `config/holidays_and_closures.json`

**Purpose**:
- Define factory closures (Christmas, New Year, maintenance shutdowns)
- Override working days from SFTP data (which may not reflect future closures)
- Ensure production schedules and delivery estimates account for non-working periods
- Visualize closures as grey bands on Gantt charts

**How it works**:
1. SFTP sync downloads `table-workdays.csv` with historical working days
2. `production_scheduling.py` and `daily_delivery_report.py` load the holidays JSON
3. JSON closure periods override CSV data (closure dates removed from working days set)
4. Production bars skip non-working days, creating visual gaps in Gantt charts
5. Delivery estimates automatically account for factory downtime

**Example configuration**:
```json
{
  "factory_closures": [
    {
      "name": "End of Year Closure 2025/2026",
      "start_date": "2025-12-13",
      "end_date": "2026-01-04",
      "reason": "Annual factory closure - Christmas and New Year",
      "type": "closure"
    }
  ],
  "_comment": "This file defines factory closures that override table-workdays.csv (which is synced from SFTP). Add new closures here as needed. Dates should be in YYYY-MM-DD format."
}
```

**Adding new closures**:
1. Edit `config/holidays_and_closures.json`
2. Add new closure entry with start_date, end_date, name, and reason
3. Re-run production scheduling or daily delivery reports
4. Gantt charts will automatically show grey bands for closure periods
5. Delivery dates will shift to account for the downtime

**Visual indicators**:
- **Grey vertical bands** on Gantt charts mark non-working days (weekends + closures)
- **Production bar gaps** show where work cannot proceed due to closures
- **"Working Days per Line" table** reflects actual workable production capacity
- **Delivery estimates** automatically push out if closures fall in the production window

**Use cases**:
- Annual factory shutdowns (Christmas, New Year)
- Maintenance periods (equipment upgrades, deep cleaning)
- Public holidays specific to South African calendar
- Ad-hoc national holidays (presidential declarations, special observances)
- Unplanned closures (load shedding, emergencies)

**Example - Adding a Presidential Holiday**:
If the President declares December 16 as a national holiday, simply add it to the JSON:
```json
{
  "factory_closures": [
    {
      "name": "Day of Reconciliation - Presidential Declaration",
      "start_date": "2025-12-16",
      "end_date": "2025-12-16",
      "reason": "National public holiday",
      "type": "holiday"
    }
  ]
}
```
Then re-run `python analyses/daily_delivery_report.py` and the updated delivery estimates will automatically account for the additional day off.

**Note**: The JSON file takes precedence over SFTP data, allowing you to define future closures that haven't yet been recorded in the ERP system's historical working days table. This makes it ideal for responding quickly to government announcements or unexpected factory shutdowns.

### Archive Settings

The system automatically manages daily backups:

- **Archive Location**: `csvs_archives/`
- **Retention Period**: 7 days (configurable)
- **Format**: ZIP compressed
- **Naming**: `csvs_archive_YYYY-MM-DD.zip`

To change retention period, edit `ARCHIVE_RETENTION_DAYS` in [sync_from_sftp.py](sync_from_sftp.py):

```python
# Archive retention settings
ARCHIVE_RETENTION_DAYS = 7  # Change to 14, 30, etc.
```

**Storage Estimate**:
- Current data: ~17MB uncompressed
- Compressed: ~5-8MB per archive
- 7 days: ~35-56MB total
- 30 days: ~150-240MB total

## Conversational BI Assistant

### Overview

The Conversational BI Assistant provides a natural language interface to all Time Clothing business intelligence tools. Instead of running individual scripts, you can ask questions and generate reports through a conversational interface.

### Features

- **Intelligent Tool Routing**: Automatically selects the right analysis tool based on your question
- **Full Report Generation**: Create comprehensive PDF reports with visualizations
- **Quick Queries**: Get instant answers to data questions without generating full reports
- **Multi-Turn Conversations**: Ask follow-up questions and refine your analysis
- **Session Memory**: Maintains conversation context for natural interactions

### Available Commands

**Report Generation:**
- "Generate a debtors analysis report"
- "Create a production scheduling report"
- "Run the cross-domain analysis"
- "Analyze delivery date estimation"
- "Generate all reports"

**Quick Data Questions:**
- "How many orders do we have?"
- "Which customers are over their credit limit?"
- "What's the average production time?"
- "Are there any delayed orders?"
- "Who are our top 10 customers?"

**Report Organization:**
- "Organize the reports"
- "Clean up the output folder"
- "Create documentation structure"

**Special Commands:**
- `help` - Show usage guide
- `exit` or `quit` - End session
- `reset` - Clear conversation history
- `save <filename>` - Save conversation to JSON
- `load <filename>` - Load previous conversation

### Technical Details

- **Model**: OpenAI GPT-4o via OpenRouter API
- **Architecture**: LLM-based function calling with 6 specialized tools
- **Tools**: debtors, production, cross-domain, delivery, cleanup, ad-hoc queries
- **API**: OpenRouter gateway (access to multiple LLMs)
- **Config**: Requires `OPENROUTER_API_KEY` in `.env` file

### Getting Started

1. **Set up API key** in `.env`:
   ```bash
   OPENROUTER_API_KEY=your_api_key_here
   ```

2. **Run the agent**:
   ```bash
   python conversational_agent.py
   ```

3. **Ask questions** or **request reports** in natural language

### Example Session

```
🤖 Time Clothing Business Intelligence Assistant
============================================================
Model: openai/gpt-4o

Type 'help' for usage guide, 'exit' or 'quit' to end session
============================================================

Ready! Ask me anything about Time Clothing's business data.

👤 You: Generate a debtors report

🤖 Assistant: I'll generate a comprehensive debtors credit risk analysis
report for you. This will analyze customer credit utilization, identify
over-limit accounts, and provide aging statistics.

[Executing run_debtors_analysis...]

✅ Debtors Credit Risk Analysis Complete!

📊 Reports Generated:
   • PDF Report: analyses/output/reports/debtors_analysis_report.pdf
   • CSV Exports: analyses/output/csvs/debtors_*.csv (5 files)
   • Charts: analyses/output/charts/debtors_*.png (3 files)

🔑 Key Findings:
   • 9 customers over credit limit (R 444,209 exposure)
   • Average payment terms: 47 days
   • Top customer: Metaversel (R 602,209 / R 500,000)

The debtors analysis is complete! I've generated a comprehensive PDF
report with visualizations and CSV exports for further analysis.

👤 You: How many of those are more than 30 days overdue?

🤖 Assistant: Let me query the data for customers over their credit
limit with payments more than 30 days overdue.

[Executing run_adhoc_query...]

✅ Query executed successfully!

💡 Answer:
Of the 9 customers over their credit limit, 6 have outstanding payments
more than 30 days overdue, representing R 298,450 in at-risk revenue.
These accounts should be prioritized for immediate collections action.

👤 You: exit

👋 Goodbye! Thank you for using Time Clothing BI Assistant.
```

## Business Data Overview

### Reference Data

**Master Data** - Core business entities:
- **Debtors**: Customer database with credit terms, payment history, VAT registration
- **Styles**: Product catalog (men's formal wear, shirts, school uniforms, ties)
- **Raw Materials**: Fabric and materials inventory with costs and lead times

**Lookup Tables** - Reference codes:
- **Floor**: Production line capacity and expected output
- **Status**: Order and production status codes
- **Workdays**: Calendar and working day definitions

### Operations Data

**Current Operations**:
- **Orders**: Active sales orders with quantities, pricing, cut numbers
- **Cutsheet**: Production cuts with size breakdowns
- **Tracking**: Real-time production stage tracking (40,000+ events)

**Historical Data**:
- Material consumption records
- Order history
- Recuts and rework
- Purchase order history

### Finance Data

**Costing**:
- Bills of material for product cost calculation

**Invoices & Debtors**:
- Customer invoicing data
- Payment tracking

**General Ledger**:
- Expense records

## Data Analysis

The project includes a Jupyter environment for data analysis:

```bash
# Activate virtual environment
source csv_analyses_venv/bin/activate

# Start JupyterLab
jupyter lab
```

### Example Analysis

```python
import pandas as pd
from pathlib import Path

# Read organized data
base_path = Path("csvs")
orders = pd.read_csv(base_path / "operations/current/orders.csv")
styles = pd.read_csv(base_path / "reference/master_data/style_master_listing.csv")

# Analyze top-selling styles
top_styles = orders.groupby('Style')['OrderQty'].sum().sort_values(ascending=False).head(10)
print(top_styles)
```

Note: You'll need to install pandas first:
```bash
pip install pandas numpy matplotlib seaborn
```

## Troubleshooting

### SFTP Connection Fails

**Problem**: Cannot connect to SFTP server

**Solution**:
- Check `.env` file has correct credentials
- Verify `SFTP_HOST` and `SFTP_PORT` are correct
- Ensure firewall allows SFTP connections (port 22)
- Try SSH key authentication instead of password
- Check `sftp_sync.log` for detailed error messages

### Files Not Found on Remote Server

**Problem**: Script reports missing files during download

**Solution**:
- Verify files exist on the SFTP server
- Check `SFTP_REMOTE_DIR` in `.env` is correct
- File names in [config.json](config.json) must match exactly (case-sensitive)
- Use an SFTP client to browse the remote directory

### Download Verification Failed

**Problem**: Files download but verification fails

**Solution**:
- Check available disk space
- Ensure stable network connection
- File may be in use by another process
- Re-run the sync script (it will retry failed files)

### Permission Errors

**Problem**: Cannot create folders or move files

**Solution**:
- Check folder permissions on local system
- Ensure you have write access to the directory
- On Windows, close any programs that might have files open (Excel, etc.)

### SSH Key Authentication Issues

**Problem**: SSH key authentication not working

**Solution**:
- Ensure `SFTP_KEY_PATH` points to correct private key file
- Key must be in OpenSSH format (not PuTTY .ppk)
- Check key file permissions: `chmod 600 /path/to/key`
- Try password authentication temporarily to isolate issue

## Development

### Project Structure

```
csv_analyses/                          # Project root
├── .env                               # SFTP credentials (gitignored)
├── .gitignore                         # Git ignore rules
├── config.json                        # File organization config
├── requirements.txt                   # Python dependencies
├── sync_from_sftp.py                  # Main SFTP sync script
├── sftp_sync.log                      # Sync log file (auto-created)
├── README.md                          # This file
├── csv_analyses_venv/                 # Virtual environment
├── csvs_archives/                     # Daily backups (gitignored, auto-created)
│   ├── csvs_archive_2025-11-18.zip
│   ├── csvs_archive_2025-11-17.zip
│   └── ... (7 days retained)
└── csvs/                              # Data directory
    ├── organise_time_clothing_files.py  # Manual organization script
    ├── reset_to_flat.py                 # Flattening script
    └── [organized folders]              # Created by sync script
```

### Running Tests

**Test SFTP Connection:**
```bash
# Dry run to test connection (download one file)
python sync_from_sftp.py
```

**Test Manual Organization:**
1. Start with flat structure in `csvs/`
2. Run `python csvs/organise_time_clothing_files.py`
3. Verify files are in correct folders
4. Run `python csvs/reset_to_flat.py`
5. Verify files are back in base directory

### Contributing

When modifying the code:

1. **Test both directions**: Always test organize → flatten → organize cycle
2. **Update config.json**: Add new file mappings as needed
3. **Preserve simplicity**: Keep dependencies minimal (standard library preferred)
4. **Cross-platform**: Use `pathlib` for all path operations
5. **User feedback**: Add clear print statements for operations

## Future Enhancements

### Planned Features

- **Data Validation**: CSV schema validation and quality checks
- **Analysis Templates**: Pre-built Jupyter notebooks for common analyses
- **Testing**: Unit and integration tests
- **CLI Options**: Command-line flags for dry-run, verbose mode, etc.
- **Incremental Sync**: Only download files that changed since last sync
- **Email Notifications**: Alert on sync failures or completion
- **Archive Restoration**: CLI command to restore from a specific archive

### Would Be Nice

- Web interface for configuration and monitoring
- Database export (SQLite/PostgreSQL)
- Automated reporting (PDF/Excel output)
- Data visualization dashboards
- Scheduled automation (cron jobs with scheduling library)

## FAQ

**Q: Can I change the folder structure?**

A: Yes! Edit [config.json](config.json) and run the sync script. The structure is completely configurable.

**Q: How often should I run the SFTP sync?**

A: Depends on your needs. You can run manually, or set up a cron job (Linux/Mac) or Task Scheduler (Windows) to run automatically (e.g., daily at 2am).

**Q: What happens if the sync fails partway through?**

A: The script continues downloading other files even if some fail. Check `sftp_sync.log` for details. Re-running the script will attempt failed files again.

**Q: Can I use this with a different SFTP server?**

A: Yes! Just update the `.env` file with your server credentials. The script works with any SFTP server.

**Q: Does this modify my CSV files?**

A: No, it only downloads and moves them. The contents remain unchanged.

**Q: What happens to old data when I run the sync daily?**

A: Before each sync, the existing csvs/ directory is automatically archived to csvs_archives/ with a date stamp. Archives older than 7 days are automatically deleted. This gives you a week of historical data for recovery if needed.

**Q: Can I keep some files in the base directory?**

A: Yes. Only files listed in config.json are downloaded and organized. Other files are ignored.

**Q: Is my data secure?**

A: Yes. SFTP is encrypted in transit. The `.env` file with credentials is gitignored. For extra security, use SSH key authentication instead of passwords.

**Q: Can I download from multiple SFTP servers?**

A: Not currently. You'd need to run the script multiple times with different `.env` configurations, or modify the script to support multiple servers.

## License

[Add your license here]

## Contact

**Project Owner**: [Add contact info]

**Support**: [Add support channel]

## Acknowledgments

Built for Time Clothing's data management needs.

---

## Additional Resources

### Analysis Systems

- **[analyses/DEBTORS_GUIDE.md](analyses/DEBTORS_GUIDE.md)** - 📊 Phase 1: Debtors & Credit Risk Analysis
  - How to run standalone debtors analysis
  - Understanding credit risk categories
  - CSV reports and business use cases
  - Daily collections workflow

- **[analyses/ANALYSIS_GUIDE.md](analyses/ANALYSIS_GUIDE.md)** - 🤖 AI-Powered Query System
  - Natural language queries (e.g., "Show top 5 customers by revenue")
  - Agentic reflection pattern
  - Interactive analysis workflow

### Configuration & Scripts

- **[config.json](config.json)** - File organization configuration
- **[sync_from_sftp.py](sync_from_sftp.py)** - Main SFTP sync script
- **[organise_time_clothing_files.py](csvs/organise_time_clothing_files.py)** - Manual organization script
- **[reset_to_flat.py](csvs/reset_to_flat.py)** - Flattening script
- **[implementation_plan.md](implementation_plan.md)** - Phased development roadmap (Phases 1-5)

---

**Last Updated**: 2025-11-23

**Version**: 5.0.0 (Phase 5: Daily Morning Meeting Reports - Complete)
