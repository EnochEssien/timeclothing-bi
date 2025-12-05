"""
Time Clothing Analysis Utilities

Handles CSV loading, schema generation, and OpenAI API calls for the analysis workflow.
"""

import os
import json
from pathlib import Path
from typing import Dict, Any
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables
load_dotenv()

# Initialize OpenAI client with OpenRouter
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY")
)

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSVS_DIR = PROJECT_ROOT / "csvs"


def load_all_csvs() -> Dict[str, pd.DataFrame]:
    """
    Load all CSV files from the organized folder structure.

    Returns:
        Dictionary mapping CSV names to DataFrames
        Keys are simplified names without .csv extension
    """
    dataframes = {}

    # Walk through csvs directory and find all CSV files
    for csv_path in CSVS_DIR.rglob("*.csv"):
        # Create a friendly name: filename without extension
        name = csv_path.stem

        try:
            # Try UTF-8 first, then fall back to latin-1 for special characters
            try:
                df = pd.read_csv(csv_path, encoding='utf-8')
            except UnicodeDecodeError:
                df = pd.read_csv(csv_path, encoding='latin-1')

            dataframes[name] = df
            print(f"✓ Loaded {name}: {len(df)} rows, {len(df.columns)} columns")
        except Exception as e:
            print(f"✗ Failed to load {csv_path.name}: {e}")

    return dataframes


def build_schema_text(dataframes: Dict[str, pd.DataFrame]) -> str:
    """
    Build a comprehensive schema description for all CSV files.

    Args:
        dataframes: Dictionary of DataFrames

    Returns:
        Formatted schema text describing all tables
    """
    schema_lines = []

    # Group by category based on folder structure
    categories = {
        "reference/master_data": [],
        "reference/lookup_tables": [],
        "operations/current": [],
        "operations/history": [],
        "finance/costing": [],
        "finance/invoices_and_debtors": [],
        "finance/gl": [],
        "misc": []
    }

    # Categorize files
    for csv_path in CSVS_DIR.rglob("*.csv"):
        name = csv_path.stem
        relative_path = csv_path.relative_to(CSVS_DIR)

        # Determine category
        if "reference/master_data" in str(relative_path):
            categories["reference/master_data"].append(name)
        elif "reference/lookup_tables" in str(relative_path):
            categories["reference/lookup_tables"].append(name)
        elif "operations/current" in str(relative_path):
            categories["operations/current"].append(name)
        elif "operations/history" in str(relative_path):
            categories["operations/history"].append(name)
        elif "finance/costing" in str(relative_path):
            categories["finance/costing"].append(name)
        elif "finance/invoices_and_debtors" in str(relative_path):
            categories["finance/invoices_and_debtors"].append(name)
        elif "finance/gl" in str(relative_path):
            categories["finance/gl"].append(name)
        else:
            categories["misc"].append(name)

    schema_lines.append("=" * 70)
    schema_lines.append("TIME CLOTHING DATA SCHEMA")
    schema_lines.append("=" * 70)

    for category, files in categories.items():
        if not files:
            continue

        schema_lines.append(f"\n[{category.upper()}]")
        for name in sorted(files):
            if name in dataframes:
                df = dataframes[name]
                schema_lines.append(f"\n  {name}:")
                schema_lines.append(f"    Rows: {len(df)}")
                schema_lines.append(f"    Columns: {len(df.columns)}")
                schema_lines.append(f"    Fields:")
                for col, dtype in df.dtypes.items():
                    # Show sample values for better understanding
                    sample = df[col].dropna().head(2).tolist()
                    sample_str = f" (e.g., {sample})" if sample else ""
                    schema_lines.append(f"      - {col}: {dtype}{sample_str}")

    schema_lines.append("\n" + "=" * 70)
    return "\n".join(schema_lines)


def get_llm_response(prompt: str, model: str = "openai/gpt-4o-mini") -> str:
    """
    Get response from OpenRouter API.

    Args:
        prompt: The prompt to send
        model: Model to use (default: openai/gpt-4o-mini)

    Returns:
        LLM response text
    """
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )
    return response.choices[0].message.content


def get_llm_response_with_system(system_prompt: str, user_prompt: str, model: str = "openai/gpt-4o-mini") -> str:
    """
    Get response from OpenRouter API with system message.

    Args:
        system_prompt: System message
        user_prompt: User message
        model: Model to use (default: openai/gpt-4o-mini)

    Returns:
        LLM response text
    """
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0
    )
    return response.choices[0].message.content


def format_dataframe_display(df: pd.DataFrame, max_rows: int = 20) -> str:
    """
    Format a DataFrame for console display.

    Args:
        df: DataFrame to format
        max_rows: Maximum rows to show

    Returns:
        Formatted string representation
    """
    if len(df) <= max_rows:
        return str(df)
    else:
        # Show first and last rows
        head_rows = max_rows // 2
        tail_rows = max_rows - head_rows
        return f"{df.head(head_rows)}\n\n... ({len(df) - max_rows} more rows) ...\n\n{df.tail(tail_rows)}"


def save_output(content: Any, output_path: str, output_type: str = "auto"):
    """
    Save analysis output (DataFrame, plot, or text).

    Args:
        content: Content to save
        output_path: Path to save to
        output_type: Type of output ('dataframe', 'plot', 'text', or 'auto')
    """
    output_path = Path(output_path)

    if output_type == "auto":
        if isinstance(content, pd.DataFrame):
            output_type = "dataframe"
        elif isinstance(content, str):
            output_type = "text"
        else:
            output_type = "text"

    if output_type == "dataframe":
        if output_path.suffix == ".csv":
            content.to_csv(output_path, index=False)
        elif output_path.suffix == ".xlsx":
            content.to_excel(output_path, index=False)
        else:
            content.to_csv(output_path, index=False)
        print(f"✓ DataFrame saved to: {output_path}")

    elif output_type == "text":
        output_path.write_text(str(content))
        print(f"✓ Text saved to: {output_path}")


if __name__ == "__main__":
    # Test the utilities
    print("Testing Time Clothing Analysis Utilities\n")

    print("Loading all CSV files...")
    dfs = load_all_csvs()
    print(f"\nLoaded {len(dfs)} CSV files\n")

    print("Building schema...")
    schema = build_schema_text(dfs)
    print(schema)
