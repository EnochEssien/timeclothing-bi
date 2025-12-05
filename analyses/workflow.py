"""
Time Clothing Analysis Workflow

Interactive analysis system using agentic reflection pattern for business intelligence.
"""

import json
from datetime import datetime
from pathlib import Path
import pandas as pd

import utils
from code_generator import generate_analysis_code
from code_executor import execute_code
from result_reflector import reflect_on_result, fix_broken_code

# ============================================================================
# MODEL CONFIGURATION - Change model here
# ============================================================================
DEFAULT_MODEL = "openai/gpt-5-mini"  # Options: openai/gpt-5-mini, openai/gpt-4o, anthropic/claude-3.5-sonnet, google/gemini-pro
# ============================================================================


def generate_conversational_answer(query: str, result, model: str) -> str:
    """
    Generate a conversational, human-friendly answer from the analysis result.

    Args:
        query: The user's original question
        result: The analysis result (DataFrame, scalar, etc.)
        model: Model to use for generating the answer

    Returns:
        Conversational answer string
    """
    # Format the result for the prompt
    if result is None:
        result_text = "No result was returned."
    elif isinstance(result, pd.DataFrame):
        result_text = f"Analysis Result (DataFrame with {len(result)} rows):\n{result.to_string()}"
    elif isinstance(result, pd.Series):
        result_text = f"Analysis Result (Series):\n{result.to_string()}"
    else:
        result_text = f"Analysis Result: {result}"

    prompt = f"""You are a business analyst providing insights to a client.

The user asked: "{query}"

The analysis produced this result:
{result_text}

Write a clear, conversational answer to the user's question based on this result.
- Be concise and direct
- Use natural language, not technical jargon
- Highlight key insights
- Format numbers with commas for readability
- If the result is a table, summarize the key findings

Do not include any prefixes like "Based on the analysis" or "The result shows". Just answer the question directly.
"""

    return utils.get_llm_response(prompt, model)


def serialize_result(result):
    """Convert result to JSON-serializable format."""
    if result is None:
        return None
    elif isinstance(result, pd.DataFrame):
        return {
            "type": "DataFrame",
            "data": result.to_dict(orient='records'),
            "shape": list(result.shape),
            "columns": list(result.columns)
        }
    elif isinstance(result, pd.Series):
        return {
            "type": "Series",
            "data": result.to_dict(),
            "length": len(result)
        }
    else:
        return {"type": "scalar", "value": str(result)}


def run_analysis(
    query: str,
    dataframes: dict,
    schema: str,
    model: str = None,
    enable_reflection: bool = True
):
    """
    Run the complete analysis workflow with reflection.

    Steps:
    1. Generate V1 code from query
    2. Execute V1 code
    3. Reflect on results (if enabled)
    4. Generate and execute V2 code (if improvements suggested)

    Args:
        query: Natural language business query
        dataframes: Dictionary of loaded DataFrames
        schema: Schema text
        model: OpenRouter model to use (uses DEFAULT_MODEL if None)
        enable_reflection: Whether to enable the reflection step

    Returns:
        Dictionary with analysis metadata including result, code, feedback, etc.
    """
    # Use default model if none specified
    if model is None:
        model = DEFAULT_MODEL

    analysis_log = {
        "query": query,
        "timestamp": datetime.now().isoformat(),
        "model": model,
        "reflection_enabled": enable_reflection
    }

    print("\n" + "=" * 70)
    print("AGENTIC ANALYSIS WORKFLOW")
    print("=" * 70)
    print(f"\nQuery: {query}")

    # Step 1: Generate V1 code
    print("\n[1/4] Generating analysis code (V1)...")
    code_v1 = generate_analysis_code(query, schema, model)
    analysis_log["code_v1"] = code_v1
    print("✓ Code generated")

    # Step 2: Execute V1
    print("\n[2/4] Executing V1 code...")
    success_v1, result_v1, error_v1 = execute_code(code_v1, dataframes, verbose=True)

    analysis_log["v1_success"] = success_v1
    analysis_log["v1_error"] = error_v1 if not success_v1 else None

    if success_v1:
        print(f"✓ Analysis completed successfully")
    else:
        print(f"✗ V1 execution failed")

    if not enable_reflection:
        # Generate conversational answer
        print("\n[3/3] Generating conversational answer...")
        conversational_answer = generate_conversational_answer(query, result_v1, model)
        analysis_log["conversational_answer"] = conversational_answer

        print("\n" + "=" * 70)
        print("ANSWER")
        print("=" * 70)
        print(conversational_answer)
        print("=" * 70)

        print("\n" + "=" * 70)
        print("WORKFLOW COMPLETE (Reflection disabled)")
        print("=" * 70)

        analysis_log["final_result"] = serialize_result(result_v1)
        analysis_log["used_version"] = "v1"
        return result_v1, analysis_log

    # Step 3: Reflect on V1
    print("\n[3/4] Reflecting on results and generating improvements (V2)...")

    if success_v1:
        # Normal reflection
        feedback, code_v2 = reflect_on_result(
            query=query,
            original_code=code_v1,
            result=result_v1,
            model=model
        )
    else:
        # Fix broken code
        print("Attempting to fix the code based on error message...")
        code_v2 = fix_broken_code(
            query=query,
            broken_code=code_v1,
            error_message=error_v1,
            schema=schema,
            model=model
        )
        feedback = f"Code failed with error: {error_v1}. Attempting fix..."

    analysis_log["feedback"] = feedback
    analysis_log["code_v2"] = code_v2

    print("\n" + "=" * 70)
    print("LLM REFLECTION FEEDBACK")
    print("=" * 70)
    print(feedback)
    print("=" * 70)

    # Check if improvements were suggested
    if code_v2.strip() == code_v1.strip():
        print("\n✓ No improvements suggested - V1 result is good")

        # Generate conversational answer from V1 result
        print("\n[4/4] Generating conversational answer...")
        conversational_answer = generate_conversational_answer(query, result_v1, model)
        analysis_log["conversational_answer"] = conversational_answer

        print("\n" + "=" * 70)
        print("ANSWER")
        print("=" * 70)
        print(conversational_answer)
        print("=" * 70)

        print("\n" + "=" * 70)
        print("WORKFLOW COMPLETE")
        print("=" * 70)

        analysis_log["final_result"] = serialize_result(result_v1)
        analysis_log["used_version"] = "v1"
        analysis_log["v2_attempted"] = False
        return result_v1, analysis_log

    # Step 4: Execute V2
    print("\n[4/4] Executing improved code (V2)...")
    success_v2, result_v2, error_v2 = execute_code(code_v2, dataframes, verbose=True)

    analysis_log["v2_success"] = success_v2
    analysis_log["v2_error"] = error_v2 if not success_v2 else None
    analysis_log["v2_attempted"] = True

    if success_v2:
        print(f"✓ Improved analysis completed successfully")
        final_result = result_v2
        used_version = "v2"
    else:
        print(f"✗ V2 execution also failed: {error_v2}")
        print("Falling back to V1 result")
        final_result = result_v1
        used_version = "v1_fallback"

    print("\n" + "=" * 70)
    print("WORKFLOW COMPLETE")
    print("=" * 70)

    analysis_log["final_result"] = serialize_result(final_result)
    analysis_log["used_version"] = used_version

    # Generate conversational answer from the result
    print("\n[5/5] Generating conversational answer...")
    conversational_answer = generate_conversational_answer(query, final_result, model)
    analysis_log["conversational_answer"] = conversational_answer

    print("\n" + "=" * 70)
    print("ANSWER")
    print("=" * 70)
    print(conversational_answer)
    print("=" * 70)

    return final_result, analysis_log


def main():
    """
    Main interactive loop for Time Clothing analysis.
    """
    # Create timestamped session file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_file = Path(f"session_{timestamp}.json")
    session_data = {
        "session_start": datetime.now().isoformat(),
        "analyses": []
    }

    print("\n" + "=" * 70)
    print("TIME CLOTHING BUSINESS INTELLIGENCE SYSTEM")
    print("=" * 70)
    print(f"\nSession file: {session_file}")

    # Load all data once
    print("\nLoading CSV files...")
    dataframes = utils.load_all_csvs()
    print(f"\n✓ Loaded {len(dataframes)} tables")

    # Build schema
    print("\nBuilding data schema...")
    schema = utils.build_schema_text(dataframes)
    print("✓ Schema ready")

    # Show available tables
    print("\n" + "=" * 70)
    print("AVAILABLE TABLES")
    print("=" * 70)
    for name in sorted(dataframes.keys()):
        df = dataframes[name]
        print(f"  • {name}: {len(df)} rows, {len(df.columns)} columns")

    # Ask about reflection preference
    print("\n" + "=" * 70)
    reflection_input = input("\nEnable reflection (LLM critique and improvement)? (y/n, default: y): ").strip().lower()
    enable_reflection = reflection_input != 'n'

    # Main query loop
    analysis_count = 0

    try:
        while True:
            analysis_count += 1

            print("\n" + "-" * 70)
            print(f"\n[Analysis #{analysis_count}]")

            # Get query from user
            query = input("\nEnter your business query (or 'end' to quit):\n> ").strip()

            # Check for exit
            if query.lower() in ['end', 'quit', 'exit', 'q']:
                break

            if not query:
                print("No query provided. Please try again.")
                continue

            # Run analysis
            try:
                result, analysis_log = run_analysis(
                    query=query,
                    dataframes=dataframes,
                    schema=schema,
                    enable_reflection=enable_reflection
                )

                # Create simplified Q&A entry for session
                qa_entry = {
                    "question": query,
                    "answer": analysis_log.get("conversational_answer", "No answer generated")
                }

                # Append to session
                session_data["analyses"].append(qa_entry)

                # Save session file after each analysis
                with open(session_file, 'w') as f:
                    json.dump(session_data, f, indent=2)

                print(f"\n✓ Analysis saved to: {session_file}")

            except KeyboardInterrupt:
                print("\n\n" + "=" * 70)
                print("Workflow interrupted by user (Ctrl+C)")
                print("=" * 70)
                break
            except Exception as e:
                print(f"\n✗ Workflow error: {e}")
                import traceback
                traceback.print_exc()
                print("Let's try another analysis...")
                continue

    finally:
        # Final save and summary
        session_data["session_end"] = datetime.now().isoformat()
        with open(session_file, 'w') as f:
            json.dump(session_data, f, indent=2)

        print("\n" + "=" * 70)
        print("SESSION SUMMARY")
        print("=" * 70)
        print(f"Total analyses: {len(session_data['analyses'])}")
        print(f"Session saved to: {session_file}")
        print("\n" + "=" * 70)
        print("Thank you for using Time Clothing BI System!")
        print("=" * 70)


if __name__ == "__main__":
    main()
