# Time Clothing Business Intelligence System

AI-powered natural language analysis system for Time Clothing CSV data using the **agentic reflection pattern**.

## Overview

This system allows you to ask business questions in natural language and get automated pandas analysis with LLM-powered code generation, execution, and reflection.

**Workflow:**
1. **Load Data** → Load all CSV files from organized folder structure
2. **Generate V1 Code** → LLM creates pandas analysis code from your query
3. **Execute V1** → Run the code and get results
4. **Reflect** → LLM critiques the results and suggests improvements
5. **Generate & Execute V2** → Create and run improved analysis

## Quick Start

### Prerequisites

1. **Python 3.11+** with virtual environment activated
2. **CSV data** synced via `sync_from_sftp.py` (should be in `csvs/` folder)
3. **OpenAI API key** in `.env` file (already configured)

### Installation

```bash
# From project root
cd csv_analyses

# Activate virtual environment
source csv_analyses_venv/bin/activate  # macOS/Linux
# OR
csv_analyses_venv\Scripts\activate     # Windows

# Install analysis dependencies
pip install -r requirements.txt
```

### Running the System

```bash
# From csv_analyses directory
cd analyses
python workflow.py
```

## Example Queries

**Simple Queries:**
- "How many orders do we have in total?"
- "Show me the top 5 customers by order count"
- "What is the total value of all orders?"

**Aggregation Queries:**
- "Show monthly order trends for 2024"
- "Which styles are most popular by quantity ordered?"
- "Compare order volumes by quarter"

**Join Queries:**
- "Show me orders with customer names from the debtors table"
- "What are the most commonly used raw materials?"
- "Which customers have the highest invoice totals?"

**Production Queries:**
- "Show production tracking summary by floor"
- "How many cuts are currently in production?"
- "What is the average production lead time?"

**Financial Queries:**
- "Show revenue trends by month"
- "What are the top expense categories from GL?"
- "Calculate average invoice value by customer"

## Module Structure

```
analyses/
├── workflow.py           # Main orchestrator (run this)
├── utils.py              # CSV loader, schema builder, OpenAI client
├── code_generator.py     # Generate pandas code from queries
├── code_executor.py      # Safe code execution
├── result_reflector.py   # LLM critique and improvement
└── README.md             # This file
```

### Available DataFrames

The system automatically loads all CSVs from the organized structure:

**Reference Data:**
- `debtors_master_file_listing` - Customer database
- `raw_materials` - Inventory materials
- `style_master_listing` - Product catalog
- `table_floor`, `table_status`, `table_workdays` - Lookup tables

**Operations:**
- `orders` - Active sales orders
- `cutsheet` - Production cuts
- `tracking` - Production stage tracking
- `consumption`, `yearly_consumption` - Material usage
- `yearly_orders`, `yearly_recuts`, `yearly_po_history` - Historical data

**Finance:**
- `yearly_bills_of_material` - Product costing
- `yearly_invoices` - Customer invoicing
- `yearly_gl_expenses` - General ledger

## Features

### 1. Natural Language Queries
Ask business questions in plain English - the LLM translates them to pandas code.

### 2. Automatic Code Generation
The system generates production-ready pandas code with:
- Proper joins across multiple tables
- Aggregations and grouping
- Filtering and sorting
- Optional visualizations

### 3. Reflection & Improvement
After seeing initial results, the LLM:
- Critiques the analysis approach
- Suggests improvements
- Generates refined code
- Re-executes for better results

### 4. Safe Execution
- Sandboxed code execution
- Error handling and recovery
- No file system access (uses pre-loaded DataFrames)

### 5. Result Saving
- Save DataFrames as CSV or Excel
- Save visualizations as PNG
- Export analysis results

## Configuration

### Model Selection

Default: `openai/gpt-5-mini` (via OpenRouter API)

To change models, edit `DEFAULT_MODEL` in `workflow.py`:
```python
DEFAULT_MODEL = "openai/gpt-5-mini"     # Fast, cost-effective (current)
# or
DEFAULT_MODEL = "openai/gpt-4o"         # More powerful
# or
DEFAULT_MODEL = "anthropic/claude-3.5-sonnet"  # Claude alternative
```

The system uses **OpenRouter** for flexible model switching across providers.

### Enabling/Disabling Reflection

On startup, you'll be asked:
```
Enable reflection (LLM critique and improvement)? (y/n, default: y):
```

- **Yes (y)**: Full workflow with reflection (recommended)
- **No (n)**: Skip reflection, faster results

## Tips for Better Results

1. **Be specific**: "Show top 10 customers by total order value" is better than "show customers"

2. **Use table names**: Reference specific tables when helpful - "from the debtors table"

3. **Specify format**: "as a bar chart" or "as a table" or "with monthly breakdown"

4. **Request joins**: "join orders with debtors to show customer names"

5. **Set time ranges**: "for 2024" or "in Q1" or "last 6 months"

## Troubleshooting

### "No module named 'openai'"
Run: `pip install -r requirements.txt`

### "OPENAI_API_KEY not found"
Check that `.env` file exists in project root with your API key

### "DataFrame 'orders' not found"
Ensure CSVs are synced: `python sync_from_sftp.py` from project root

### Code execution fails
The reflection system will automatically attempt to fix errors. If it persists, try rephrasing your query.

## Limitations

- **Read-only**: Cannot modify source CSV files
- **No real-time data**: Works with synced snapshots
- **Token limits**: Very complex queries may hit API limits
- **Pandas only**: No SQL database queries (yet)

## Future Enhancements

- **Multi-turn conversations**: Ask follow-up questions
- **Visualization templates**: Pre-built chart types
- **Scheduled reports**: Automated daily/weekly reports
- **Export to dashboard**: Push results to BI tools
- **Query history**: Save and replay previous analyses

## Example Session

```
TIME CLOTHING BUSINESS INTELLIGENCE SYSTEM
======================================================================

Loading CSV files...
✓ Loaded orders: 6403 rows, 15 columns
✓ Loaded debtors_master_file_listing: 1076 rows, 25 columns
[... more files ...]

✓ Loaded 18 tables

Enable reflection (LLM critique and improvement)? (y/n, default: y): y

----------------------------------------------------------------------

[Analysis #1]

Enter your business query (or 'end' to quit):
> Show me the top 5 customers by total order count

======================================================================
AGENTIC ANALYSIS WORKFLOW
======================================================================

Query: Show me the top 5 customers by total order count

[1/4] Generating analysis code (V1)...
✓ Code generated

[2/4] Executing V1 code...
[... shows generated code ...]
✓ Analysis completed successfully

[3/4] Reflecting on results and generating improvements (V2)...

======================================================================
LLM REFLECTION FEEDBACK
======================================================================
The analysis correctly identifies the top 5 customers. However, it
would be more useful to also show the total order value alongside
the count. Let me improve the code to include both metrics.
======================================================================

[4/4] Executing improved code (V2)...
[... shows improved results with both count and value ...]
✓ Improved analysis completed successfully

======================================================================
WORKFLOW COMPLETE
======================================================================

Save result to file? (y/n): n

----------------------------------------------------------------------

[Analysis #2]

Enter your business query (or 'end' to quit):
> end

======================================================================
Thank you for using Time Clothing BI System!
======================================================================
```

## Support

For issues or questions about the analysis system, check:
1. Main project [README.md](../README.md)
2. CSV sync logs: `sftp_sync.log`
3. Git repository history for implementation details

---

**Version**: 1.0.0
**Last Updated**: 2025-11-17
