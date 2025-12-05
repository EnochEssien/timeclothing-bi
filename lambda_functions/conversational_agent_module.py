"""
Conversational Agent Module - Lambda Compatible
Refactored from conversational_agent.py for use in AWS Lambda
"""

import os
import sys
from typing import List, Dict, Any
from openai import OpenAI

# Add /tmp to path (where CSVs are downloaded)
sys.path.insert(0, '/tmp')


def process_message(
    user_message: str,
    conversation_history: List[Dict[str, str]] = None,
    api_key: str = None
) -> str:
    """
    Process a single message through the conversational agent.

    Args:
        user_message: User's question
        conversation_history: List of previous messages
        api_key: OpenRouter API key

    Returns:
        str: AI response
    """
    if conversation_history is None:
        conversation_history = []

    if not api_key:
        raise ValueError("OpenRouter API key is required")

    # Initialize OpenAI client (configured for OpenRouter)
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key
    )

    # Build system prompt with business context
    system_prompt = get_system_prompt()

    # Build message list
    messages = [
        {"role": "system", "content": system_prompt}
    ] + conversation_history + [
        {"role": "user", "content": user_message}
    ]

    # Get tool definitions
    tools = get_tool_definitions()

    # Call LLM with function calling
    try:
        response = client.chat.completions.create(
            model="openai/gpt-4o",
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.7,
            max_tokens=2000
        )

        # Check if tool was called
        if response.choices[0].message.tool_calls:
            # Execute tool(s) and get results
            tool_results = execute_tools(response.choices[0].message.tool_calls)

            # Add tool results to conversation
            messages.append(response.choices[0].message)
            for tool_result in tool_results:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_result["id"],
                    "content": tool_result["result"]
                })

            # Get final response with tool results
            final_response = client.chat.completions.create(
                model="openai/gpt-4o",
                messages=messages,
                temperature=0.7,
                max_tokens=2000
            )

            return final_response.choices[0].message.content

        else:
            # No tool called, return direct response
            return response.choices[0].message.content

    except Exception as e:
        print(f"Error in process_message: {str(e)}")
        return f"I apologize, but I encountered an error: {str(e)}. Please try again."


def get_system_prompt() -> str:
    """Get comprehensive system prompt for the agent."""
    return """You are a Business Intelligence Assistant for Time Clothing, a South African clothing manufacturer.

**Your Capabilities**:
1. **Debtors Analysis**: Credit risk, payment terms, outstanding balances
2. **Production Scheduling**: FIFO queues, capacity planning, delivery estimates
3. **Cash Flow Forecasting**: Revenue projections, payment expectations
4. **Daily Reports**: Delivery reports, debtors reports, cash flow reports
5. **Ad-hoc Queries**: Answer specific questions about orders, customers, production

**Data Available**:
- 1,076 customers (debtors_master_file_listing.csv)
- 6,403 orders (orders.csv)
- 6 production lines (L01-L05, table-floor.csv)
- Fabric tracking (po_fabrics.csv, yearly_po_history.csv)
- Invoice history (yearly_invoices.csv)

**Business Context**:
- South African operations (currency: ZAR, VAT: 15%)
- Production: 6 floors with different capacities
- Fabric-aware scheduling (Tier 1: In Stock, Tier 2: On Order, Tier 3: Not Ordered)
- Working days calendar (excludes weekends and factory closures)

**Instructions**:
- Use tools to access data and generate reports
- Provide clear, actionable business insights
- Include specific numbers and examples when possible
- Format currency as "R X,XXX" (South African Rand)
- Be concise but comprehensive

If the user asks for a report, use the appropriate tool. For quick questions, use the ad-hoc query tool or answer directly if you have the information."""


def get_tool_definitions() -> List[Dict[str, Any]]:
    """Get OpenAI function calling tool definitions."""
    # Note: In Lambda, we'll use simplified versions of tools
    # Full tool execution may require calling other Lambdas or EC2 endpoints

    return [
        {
            "type": "function",
            "function": {
                "name": "run_adhoc_query",
                "description": "Execute a pandas query on the business data to answer specific questions about orders, customers, production, etc.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Natural language query about the data (e.g., 'How many orders are in production?')"
                        }
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_summary_stats",
                "description": "Get quick summary statistics about the business (total orders, customers, capacity, etc.)",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }
        }
    ]


def execute_tools(tool_calls: List[Any]) -> List[Dict[str, str]]:
    """Execute tool calls and return results."""
    results = []

    for tool_call in tool_calls:
        function_name = tool_call.function.name
        arguments = eval(tool_call.function.arguments)  # Parse JSON arguments

        try:
            if function_name == "run_adhoc_query":
                result = run_adhoc_query_simple(arguments.get("query", ""))
            elif function_name == "get_summary_stats":
                result = get_summary_stats()
            else:
                result = f"Unknown tool: {function_name}"

            results.append({
                "id": tool_call.id,
                "result": result
            })

        except Exception as e:
            results.append({
                "id": tool_call.id,
                "result": f"Error executing {function_name}: {str(e)}"
            })

    return results


def run_adhoc_query_simple(query: str) -> str:
    """
    Execute a simple pandas query on the data.
    Simplified version for Lambda - loads data from /tmp.
    """
    try:
        import pandas as pd

        # Load orders data (most common query target)
        orders = pd.read_csv('/tmp/orders.csv', encoding='utf-8', low_memory=False)

        # Simple query examples
        if "how many orders" in query.lower():
            total = len(orders)
            incomplete = len(orders[orders['Status'] < 20])
            return f"Total orders: {total:,}\nIncomplete orders (Status < 20): {incomplete:,}"

        elif "capacity" in query.lower() or "production" in query.lower():
            floors = pd.read_csv('/tmp/table-floor.csv', encoding='utf-8')
            capacity_summary = floors[['Floor', 'Capacity']].to_string(index=False)
            return f"Production Line Capacities:\n{capacity_summary}"

        else:
            # General fallback
            return f"Query received: '{query}'. For complex queries, please use the full reporting tools or be more specific."

    except Exception as e:
        return f"Error processing query: {str(e)}"


def get_summary_stats() -> str:
    """Get quick summary statistics."""
    try:
        import pandas as pd

        orders = pd.read_csv('/tmp/orders.csv', encoding='utf-8', low_memory=False)
        debtors = pd.read_csv('/tmp/debtors_master_file_listing.csv', encoding='utf-8', low_memory=False)

        stats = f"""**Time Clothing Business Summary**

📊 **Orders**:
- Total Orders: {len(orders):,}
- Incomplete Orders: {len(orders[orders['Status'] < 20]):,}
- Complete Orders: {len(orders[orders['Status'] >= 20]):,}

👥 **Customers**:
- Total Customers: {len(debtors):,}
- Customers with Credit Limits: {len(debtors[debtors['CreditLimit'] > 0]):,}

🏭 **Production**:
- Active Production Lines: 5 (L01-L05)
- Total Daily Capacity: ~5,000 units/day

💰 **Financial**:
- Total Outstanding Debt: R {debtors['Outstanding'].sum():,.2f}
- Average Days to Pay: {debtors['DaysToPay'].mean():.1f} days
"""
        return stats

    except Exception as e:
        return f"Error getting summary stats: {str(e)}"
