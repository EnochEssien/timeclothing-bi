"""
Tool wrapper for Ad-hoc Data Query Analysis (workflow.py).

Executes workflow functions directly for conversational data queries.
"""

import sys
from pathlib import Path
from typing import Dict

# Add parent directory to path to import workflow modules
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import utils
from workflow import run_analysis


def run_adhoc_query(query: str, enable_reflection: bool = False) -> str:
    """
    Execute an ad-hoc data query using the agentic reflection workflow.

    This tool handles natural language questions about the Time Clothing business data
    that don't require full report generation. It uses a sophisticated 4-stage agentic
    reflection pattern to generate, execute, and refine Python code for answering
    data queries.

    The workflow stages:
    1. Code Generation V1 - Initial Python code generated from natural language query
    2. Execution V1 - Execute generated code against business data
    3. Reflection - Analyze results, identify issues, suggest improvements (if enabled)
    4. Code Generation V2 - Refined code if improvements needed (if enabled)
    5. Conversational Answer - Transform results into natural language response

    Supported query types:
    - Counting and aggregation ("How many orders do we have?")
    - Filtering and search ("Which customers have overdue payments?")
    - Statistical analysis ("What's the average order value?")
    - Trend analysis ("Are sales increasing?")
    - Comparison queries ("Which floor is most efficient?")
    - Top-N queries ("Who are our top 10 customers?")
    - Complex multi-step analysis ("How do late deliveries correlate with customer credit?")

    Data sources available:
    - Debtors master file (1,076 customers)
    - Orders (6,403 orders)
    - Cutsheet (6,551 production cuts)
    - Tracking (41,860 tracking events)
    - Style master listing (3,292 styles)
    - Raw materials (650 materials)
    - Financial data (invoices, GL expenses, bills of material)
    - Reference tables (floors, status codes, workdays)

    Technical approach:
    - Uses OpenRouter API (gateway to multiple LLMs)
    - Default model: openai/gpt-5-mini (fast and cost-effective)
    - Automatic code generation with pandas/numpy
    - Sandboxed execution environment
    - Optional reflection (only improves if enabled and needed)
    - Session persistence for conversation history

    Use this tool when:
    - User asks a specific data question
    - Query doesn't require full PDF report
    - Quick answer is sufficient
    - Exploratory data analysis needed
    - User wants interactive Q&A experience

    Args:
        query: Natural language question about business data
               Examples: "How many orders are delayed?",
                        "What's our total outstanding debt?",
                        "Which styles are most popular this season?"
        enable_reflection: Whether to enable agentic reflection for iterative improvement
                          (default: False for faster responses)

    Returns:
        str: Natural language answer with supporting data/statistics.
             Returns error message if query execution fails.

    Example queries and responses:
        Query: "How many orders do we have?"
        Response: "We have 6,403 orders in the system. [breakdown by status]"

        Query: "Which customers are over their credit limit?"
        Response: "9 customers are currently over their credit limit:
                   1. BIS002 Metaversel - R602,209 / R500,000 (120.4% utilized)
                   2. [additional customers...]"

        Query: "What's the average production time per floor?"
        Response: "Average production times by floor:
                   Floor A: 12.3 days
                   Floor B: 15.7 days
                   [additional floors...]"
    """
    # Validate query
    if not query or not query.strip():
        return "❌ Error: Query cannot be empty. Please provide a question about the business data."

    try:
        # Load data (only once per tool call)
        print(f"Loading CSV files for query: {query}")
        dataframes = utils.load_all_csvs()

        # Build schema
        schema = utils.build_schema_text(dataframes)

        # Run analysis using workflow's run_analysis function
        # Use reflection setting provided by user at agent startup
        result, analysis_log = run_analysis(
            query=query,
            dataframes=dataframes,
            schema=schema,
            enable_reflection=enable_reflection
        )

        # Extract the conversational answer from the log
        conversational_answer = analysis_log.get("conversational_answer", "No answer generated")

        return (
            f"✅ Query executed successfully!\n\n"
            f"📊 Query: {query}\n\n"
            f"💡 Answer:\n{conversational_answer}"
        )

    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        return (
            f"❌ Error executing ad-hoc query: {str(e)}\n\n"
            f"Query: {query}\n\n"
            f"Details:\n{error_details}"
        )
