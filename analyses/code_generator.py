"""
Code Generation Module

Generates pandas analysis code from natural language queries about Time Clothing data.
"""

import utils


def generate_analysis_code(
    query: str,
    schema: str,
    model: str = "openai/gpt-4o-mini"
) -> str:
    """
    Generate Python pandas code to answer a business query.

    Args:
        query: Natural language query about the data
        schema: Schema text describing available tables
        model: OpenRouter model to use (e.g., openai/gpt-4o-mini, anthropic/claude-3.5-sonnet)

    Returns:
        LLM response containing Python code wrapped in <execute_python> tags
    """
    prompt = f"""
You are a data analyst expert specializing in pandas and business intelligence for a clothing manufacturing company.

Return your answer *strictly* in this format:

<execute_python>
# valid python code here
</execute_python>

Do not add explanations outside the tags, only the tags and the code.

CRITICAL CONTEXT:
- Multiple DataFrames are ALREADY loaded in memory with business data
- DO NOT read from CSV files with pd.read_csv()
- DO NOT load any files
- Use the existing DataFrame variables directly

AVAILABLE DATAFRAMES (already loaded):
{schema}

IMPORTANT ANALYSIS GUIDELINES:

1. **Data Table Selection** - Choose the right table(s):
   - Tables WITHOUT 'yearly_' prefix contain CURRENT/ACTIVE data
   - Tables WITH 'yearly_' prefix contain HISTORICAL/ARCHIVE data
   - UNLESS the query explicitly asks for "historical", "all time", "yearly", or specific past periods, USE ONLY CURRENT TABLES
   - Examples:
     * "How many orders do we have?" → Use 'orders' table (current)
     * "Show me all orders from 2023" → Use 'yearly_orders' table (historical)
     * "What are our active customers?" → Use current data
     * "Total sales over the last 3 years?" → Use yearly tables

2. **Counting Logic** - Be precise about what to count:
   - When asked about "orders", count UNIQUE order numbers (orders['Order number'].nunique())
   - Each order can have multiple LINES (different items/sizes/colors)
   - Make the distinction clear: "X unique orders with Y total line items"
   - Examples:
     * "How many orders?" → Count unique 'Order number'
     * "How many line items?" → Count total rows

3. **DataFrames are loaded as variables** (without .csv extension):
   - 'orders.csv' → variable 'orders'
   - 'debtors_master_file_listing.csv' → variable 'debtors_master_file_listing'

4. **Common patterns**:
   - Join operations: Use pd.merge() to combine data from multiple tables
   - Aggregations: Use groupby(), sum(), count(), nunique(), etc.
   - Filtering: Use boolean indexing
   - Time series: Parse date columns if needed

5. **Output requirements**:
   - Store your final result in a variable called 'result'
   - The result can be a DataFrame, Series, or scalar value
   - Add clear comments explaining your analysis steps
   - Include print statements to show intermediate results if helpful

6. **For visualizations**:
   - Import seaborn (sns) and matplotlib.pyplot (plt)
   - Use seaborn for all plots (sns.barplot, sns.lineplot, etc.)
   - Add errorbar=None to seaborn functions
   - Save plots as 'analysis_chart.png' with dpi=300
   - Always call plt.close() after saving
   - Do NOT call plt.show()

7. **Import all necessary libraries** at the top of your code:
   - import pandas as pd
   - import numpy as np (if needed)
   - import seaborn as sns (if creating charts)
   - import matplotlib.pyplot as plt (if creating charts)

BUSINESS QUERY:
{query}

Generate ONLY the Python code wrapped in <execute_python> tags that will:
1. Answer the query using the available DataFrames
2. Store the result in a variable called 'result'
3. Print the result in a user-friendly format
"""

    response = utils.get_llm_response(prompt, model)
    return response


if __name__ == "__main__":
    # Test code generation
    print("Testing Code Generator\n")

    # Load data to get schema
    dfs = utils.load_all_csvs()
    schema = utils.build_schema_text(dfs)

    # Test query
    test_query = "Show me the top 5 customers by total order value"

    print(f"Query: {test_query}\n")
    print("Generating code...\n")

    code = generate_analysis_code(test_query, schema)
    print(code)
