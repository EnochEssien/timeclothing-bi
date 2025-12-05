"""
Result Reflection Module

Provides LLM-based critique and improvement of analysis results.
"""

import utils
from typing import Any
import pandas as pd


def reflect_on_result(
    query: str,
    original_code: str,
    result: Any,
    error: str = None,
    model: str = "openai/gpt-4o-mini"
) -> tuple[str, str]:
    """
    Critique an analysis result and generate improved code.

    Args:
        query: Original business query
        original_code: Code that was executed
        result: Result from execution (DataFrame, value, etc.)
        error: Error message if execution failed
        model: OpenRouter model to use (e.g., openai/gpt-4o-mini, anthropic/claude-3.5-sonnet)

    Returns:
        Tuple of (feedback: str, improved_code: str)
    """
    # Format result for the prompt
    if error:
        result_text = f"ERROR: {error}"
    elif result is None:
        result_text = "No result was returned (result variable not set)"
    elif isinstance(result, pd.DataFrame):
        result_text = f"DataFrame Result:\n{result.head(20)}\n... ({len(result)} total rows)"
    elif isinstance(result, pd.Series):
        result_text = f"Series Result:\n{result.head(20)}\n... ({len(result)} total values)"
    else:
        result_text = f"Result:\n{result}"

    system_prompt = """You are a senior data analyst reviewing analysis code and results.
Your task is to verify correctness ONLY. Be conservative - if the code works and answers the query, DO NOT suggest changes.

OUTPUT FORMAT (STRICT):
1) First, provide feedback as a JSON object:
{"feedback": "Your critique here"}

2) ONLY if there are actual errors or the query is not answered, provide improved code wrapped in:
<execute_python>
...improved code...
</execute_python>

If the code is correct and complete, just provide the feedback JSON stating it looks good."""

    user_prompt = f"""
BUSINESS QUERY:
{query}

ORIGINAL CODE:
{original_code}

RESULT:
{result_text}

CRITICAL CONSTRAINTS - DO NOT VIOLATE THESE:
1. **Variable Naming**: The result MUST be stored in a variable called 'result' (not result_top5, not final_result, exactly 'result')
2. **No Over-Engineering**: DO NOT create functions, classes, or complex abstractions unless the code is actually broken
3. **No Unsolicited Features**: DO NOT add visualizations, charts, or extra analysis unless explicitly requested in the query
4. **No Data Filtering**: DO NOT filter out data (like excluding ZZ accounts, SAMPLE customers, etc.) unless explicitly requested
5. **Keep It Simple**: If the code works and answers the query, return it unchanged

Review this analysis and answer these questions:
1. Does the result correctly answer the business query? (Yes/No and why)
2. Is any critical information missing from the answer? (Be specific)
3. Are there actual errors in the logic? (Not style issues, actual errors)

ONLY suggest improved code if:
- The result is incorrect or incomplete
- There is a logic error
- The query is not fully answered

If the code works correctly and answers the query, respond with ONLY the feedback JSON saying it looks good. DO NOT provide improved code.

Remember: DataFrames are already loaded in memory. Do not read CSV files.
"""

    response = utils.get_llm_response_with_system(system_prompt, user_prompt, model)

    # Parse response
    import re
    import json

    # Extract feedback
    try:
        json_match = re.search(r'\{"feedback":\s*"([^"]*(?:"[^"]*)*)"', response, re.DOTALL)
        if json_match:
            feedback = json_match.group(1)
        else:
            # Fallback: take first part before <execute_python>
            parts = response.split('<execute_python>')
            feedback = parts[0].strip()
    except Exception:
        feedback = "Could not parse feedback"

    # Extract improved code
    code_match = re.search(r"<execute_python>([\s\S]*?)</execute_python>", response)
    if code_match:
        improved_code = f"<execute_python>\n{code_match.group(1).strip()}\n</execute_python>"
    else:
        improved_code = original_code  # No improvements suggested

    return feedback, improved_code


def fix_broken_code(
    query: str,
    broken_code: str,
    error_message: str,
    schema: str,
    model: str = "openai/gpt-4o-mini"
) -> str:
    """
    Fix code that failed to execute.

    Args:
        query: Original business query
        broken_code: Code that failed
        error_message: Error from execution
        schema: Schema of available tables
        model: OpenRouter model to use (e.g., openai/gpt-4o-mini, anthropic/claude-3.5-sonnet)

    Returns:
        Fixed code wrapped in <execute_python> tags
    """
    prompt = f"""
You are a debugging expert. Fix the following code that failed to execute.

BUSINESS QUERY:
{query}

FAILED CODE:
{broken_code}

ERROR MESSAGE:
{error_message}

AVAILABLE DATA:
{schema}

CRITICAL REMINDERS:
- DataFrames are ALREADY loaded in memory
- DO NOT use pd.read_csv()
- DataFrame variables match CSV names (without .csv extension)
- Store final result in 'result' variable
- Import all needed libraries

Provide ONLY the fixed code wrapped in <execute_python> tags.
"""

    response = utils.get_llm_response(prompt, model)
    return response


if __name__ == "__main__":
    # Test reflection
    print("Testing Result Reflector\n")

    test_query = "Show top 5 customers"
    test_code = "<execute_python>\nresult = 'test'\nprint(result)\n</execute_python>"
    test_result = "test"

    print(f"Query: {test_query}\n")
    print("Generating feedback...\n")

    feedback, improved = reflect_on_result(test_query, test_code, test_result)

    print("=" * 70)
    print("FEEDBACK")
    print("=" * 70)
    print(feedback)
    print("=" * 70)
