#!/usr/bin/env python3
"""
Time Clothing Business Intelligence Conversational Agent (Phase 4)

A conversational interface to the Time Clothing BI system that intelligently routes
user requests to appropriate analysis tools using OpenRouter's function calling capability.

This agent provides:
- Natural language interface to all BI analyses
- Intelligent tool selection based on user intent
- Support for both full report generation and quick queries
- Multi-turn conversations for complex requests
- Error handling and graceful degradation

Usage:
    python conversational_agent.py

    Or programmatically:
    >>> from conversational_agent import TimeClothingAgent
    >>> agent = TimeClothingAgent()
    >>> agent.chat("Generate a debtors report")
    >>> agent.chat("How many orders are delayed?")

Architecture:
    User Query → OpenRouter LLM → Tool Selection → Subprocess Execution → Response

Available Tools:
    1. run_debtors_analysis - Daily debtors report (Top 10, critical risk, ratings)
    2. run_production_scheduling - Full production scheduling report
    3. run_cashflow_forecast - Daily cash flow forecast (balance + pipeline)
    4. run_daily_delivery_report - Daily delivery report (critical orders pipeline + capacity dashboard)
    5. run_cleanup - Organize output reports into documentation structure
    6. run_adhoc_query - Quick data queries without full reports

Author: Time Clothing BI Team
Version: 1.0.0
Created: 2025-11-19
"""

import os
import sys
import json
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI

# Add analyses directory to path for tool imports
sys.path.insert(0, str(Path(__file__).parent / "analyses"))

# Import all tool wrappers
from analyses.tools import (
    run_debtors_analysis,
    run_production_scheduling,
    run_cashflow_forecast,
    run_daily_delivery_report,
    run_cleanup,
    run_adhoc_query
)

# Load environment variables
load_dotenv()


# Tool function definitions for OpenAI function calling
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_debtors_analysis",
            "description": """Generate a comprehensive debtors credit risk analysis report.

This tool analyzes customer credit utilization, identifies over-limit accounts, provides near-limit warnings, and generates aging statistics for the Time Clothing debtors portfolio.

The analysis generates:
- PDF report with visualizations and executive summary
- CSV exports: top 10 debtors, over-limit accounts, near-limit warnings, zero-credit accounts, and summary statistics
- PNG charts: credit utilization distribution, top debtors bar chart, payment terms analysis

Key metrics analyzed:
- Total credit exposure across 1,076 customer accounts
- Over-limit accounts (currently ~9 accounts)
- Average payment terms (currently ~47 days)
- Credit utilization patterns
- Risk segmentation by credit limit tiers

Returns status message with report location, key findings, and file paths.""",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_production_scheduling",
            "description": """Generate a comprehensive production scheduling and efficiency analysis report.

This tool analyzes production floor operations, floor efficiency metrics, order fulfillment timelines, and identifies production bottlenecks across Time Clothing's manufacturing operations.

The analysis generates:
- PDF report with production metrics and floor-by-floor analysis
- CSV exports: floor efficiency metrics, production bottlenecks, order fulfillment statistics, late orders analysis
- PNG charts: floor efficiency comparison, production timeline distribution, bottleneck analysis, capacity utilization

Key metrics analyzed:
- Production floor efficiency (6,551 production cuts tracked)
- Average production cycle time per floor
- Order fulfillment rates and delays
- Bottleneck identification (critical path analysis)
- Capacity utilization by production floor
- Work-in-progress (WIP) inventory levels

Returns status message with report location, key findings, and file paths.""",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_cashflow_forecast",
            "description": """Generate daily cash flow forecast report for morning meetings (Phase 5 - Simplified).

This tool creates a 2-page report focused on cash flow exposure:
- Formula: Total CF Exposure = Current Outstanding Debtors + Pipeline Orders Value
- Pipeline = Orders where Status < 20 (incomplete)

The analysis generates:
- 2-page PDF report for daily morning meetings
- Page 1: Cash flow forecast by customer (Top 20)
- Page 2: Monthly rollup forecast (next 6 months)
- CSV export of full forecast

Traffic Light Logic:
- Red: Over credit limit (>100% utilization)
- Yellow: Near limit (90-100% utilization)
- Green: Within limit (<90% utilization)
- Gray: No credit limit set

Focus:
- Cash flow exposure visibility
- Customer payment monitoring
- Pipeline value tracking
- Monthly revenue forecasting

Business value:
- Quick daily cash flow snapshot
- Identify high-exposure customers
- Forecast incoming cash by month
- Support working capital planning

Returns status message with report location, key findings, and file paths.""",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_daily_delivery_report",
            "description": """Generate daily delivery report for morning meetings (Phase 5 - Simplified).

This tool creates a 2-page report focused on delivery performance and production capacity:

Page 1: Critical Orders Pipeline
- Late deliveries (Red/Amber traffic lights)
- Missing purchase orders (✗ indicators)
- Consolidated view (grouped orders by customer + date)
- ERP vs Estimated delivery comparison

Page 2: Production Capacity Dashboard
- 60-day production forecast (Gantt chart)
- All production lines (L01-L05)
- Fabric tier visualization (In Stock/On Order/Not Ordered)
- Days until each line runs dry

Traffic Light Logic:
- 🔴 Red: Late >10 days (critical delivery risk)
- 🟡 Amber/Yellow: Late 5-10 days (warning)
- 🟢 Green: On time or early (< 5 days late)

PO Status Indicators:
- ✓ Green checkmark: PO received
- ✗ Red X: PO missing (requires urgent follow-up)

Red Flags Identified:
- Late >10 days: Delivery promise at risk
- No PO <3 weeks: Urgent procurement needed
- FIFO >14 days: Queue depth concern

Business Value:
- Daily customer communication planning
- Production capacity monitoring
- Missing PO follow-up prioritization
- Realistic delivery promise management

Returns status message with report location, critical orders count, and file paths.""",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_cleanup",
            "description": """Organize and clean up analysis output files into a structured documentation hierarchy.

This tool organizes all generated reports, CSVs, and charts into a well-structured documentation directory. It moves files from analyses/output/ into organized folders with descriptive names, making it easy to navigate and find specific reports.

The cleanup operation:
- Creates organized folder structure under analyses/output/
- Moves PDF reports to categorized folders (Phase 1, 2, 2a, 3)
- Organizes CSV exports by analysis type
- Arranges charts and visualizations logically
- Preserves all original files (non-destructive operation)
- Generates a documentation index

Use cases:
- After running multiple analyses, organize all outputs
- Prepare reports for distribution or presentation
- Create clean documentation structure for archiving
- Make it easier to find specific reports or charts

Returns status message with cleanup summary and new structure.""",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_adhoc_query",
            "description": """Execute an ad-hoc data query using the agentic reflection workflow.

This tool handles natural language questions about the Time Clothing business data that don't require full report generation. It uses a sophisticated 4-stage agentic reflection pattern to generate, execute, and refine Python code for answering data queries.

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

Use this tool when:
- User asks a specific data question
- Query doesn't require full PDF report
- Quick answer is sufficient
- Exploratory data analysis needed
- User wants interactive Q&A experience

Returns natural language answer with supporting data/statistics.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural language question about business data. Examples: 'How many orders are delayed?', 'What's our total outstanding debt?', 'Which styles are most popular this season?'"
                    }
                },
                "required": ["query"]
            }
        }
    }
]


class TimeClothingAgent:
    """
    Conversational Business Intelligence Agent for Time Clothing.

    This agent uses LLM-based tool calling to intelligently route user requests
    to the appropriate analysis tools, enabling natural language interaction with
    the entire BI system.
    """

    def __init__(self, model: str = "openai/gpt-4o", enable_reflection: bool = False):
        """
        Initialize the conversational agent.

        Args:
            model: OpenRouter model to use
                   Format: "provider/model-name"
                   Examples: "openai/gpt-4o", "anthropic/claude-3.5-sonnet"
            enable_reflection: Whether to enable agentic reflection for ad-hoc queries
                              (default: False for faster responses)
        """
        # Validate API key
        if not os.getenv("OPENROUTER_API_KEY"):
            raise ValueError(
                "OPENROUTER_API_KEY not found in environment. "
                "Please add it to your .env file."
            )

        self.model = model
        self.enable_reflection = enable_reflection

        # Initialize OpenAI client pointing to OpenRouter
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        )

        # Conversation history
        self.messages: List[Dict[str, str]] = []

        # System prompt for the agent
        self.system_prompt = """You are a Business Intelligence Assistant for Time Clothing, a South African clothing manufacturing and wholesale company.

Your role is to help users:
1. Generate comprehensive analysis reports (PDF + CSV + charts)
2. Answer quick data questions about the business
3. Organize and manage analysis outputs

You have access to 6 tools:
- run_debtors_analysis: Generate daily debtors report (Top 10, critical risk, ratings)
- run_production_scheduling: Generate production scheduling and efficiency report
- run_cashflow_forecast: Generate daily cash flow forecast (balance + pipeline)
- run_daily_delivery_report: Generate daily delivery report (critical orders pipeline + capacity dashboard)
- run_cleanup: Organize all output reports into structured documentation
- run_adhoc_query: Answer quick data questions without generating full reports

IMPORTANT USAGE RULES:
1. For report requests ("generate report", "analyze", "create PDF"), use the specific report tool
2. For quick questions ("how many", "which", "what is"), use run_adhoc_query tool
3. If user asks to "organize reports" or "clean up", use run_cleanup tool
4. For cash flow questions, use run_cashflow_forecast (simplified Phase 5 report)
5. Only call one report-generation tool per user request unless explicitly asked for multiple
6. Always explain what you're doing before calling tools

RESPONSE STYLE:
- Be concise and professional
- Provide context about what analysis is being performed
- Highlight key findings from tool outputs
- Suggest next steps or related analyses when appropriate
- If a tool fails, explain the error and suggest alternatives

Business Context:
- 1,076 customer accounts (debtors)
- 6,403 orders tracked
- 6,551 production cuts
- 41,860 tracking events
- 3,292 product styles
- 650 raw materials
- Multi-floor production operations"""

        print("🤖 Time Clothing Business Intelligence Assistant")
        print("=" * 60)
        print(f"Model: {self.model}")
        print(f"Reflection: {'Enabled' if self.enable_reflection else 'Disabled'}")
        print("\nType 'help' for usage guide, 'exit' or 'quit' to end session")
        print("=" * 60)

    def chat(self, user_message: str) -> str:
        """
        Process a user message and return the agent's response.

        Args:
            user_message: Natural language query or command from user

        Returns:
            Agent's response (may include tool execution results)
        """
        # Add user message to history
        self.messages.append({"role": "user", "content": user_message})

        try:
            # Call OpenRouter with function calling
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    *self.messages
                ],
                tools=TOOLS,
                tool_choice="auto"
            )

            # Get the response message
            response_message = response.choices[0].message

            # Check if tool calls were made
            if response_message.tool_calls:
                # Add assistant's tool call message to history
                self.messages.append({
                    "role": "assistant",
                    "content": response_message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in response_message.tool_calls
                    ]
                })

                # Execute each tool call
                for tool_call in response_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    # Call the appropriate function
                    if function_name == "run_debtors_analysis":
                        result = run_debtors_analysis()
                    elif function_name == "run_production_scheduling":
                        result = run_production_scheduling()
                    elif function_name == "run_cashflow_forecast":
                        result = run_cashflow_forecast()
                    elif function_name == "run_daily_delivery_report":
                        result = run_daily_delivery_report()
                    elif function_name == "run_cleanup":
                        result = run_cleanup()
                    elif function_name == "run_adhoc_query":
                        result = run_adhoc_query(function_args["query"], enable_reflection=self.enable_reflection)
                    else:
                        result = f"Unknown function: {function_name}"

                    # Add tool result to messages
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result
                    })

                # Get final response from model after tool execution
                final_response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self.system_prompt},
                        *self.messages
                    ]
                )

                assistant_message = final_response.choices[0].message.content
            else:
                # No tool calls, just a regular response
                assistant_message = response_message.content

            # Add final assistant response to history
            self.messages.append({"role": "assistant", "content": assistant_message})

            return assistant_message

        except Exception as e:
            error_msg = f"❌ Error during conversation: {str(e)}"
            self.messages.append({"role": "assistant", "content": error_msg})
            return error_msg

    def reset_conversation(self):
        """Clear conversation history."""
        self.messages = []
        print("✅ Conversation history cleared")

    def save_conversation(self, filepath: str):
        """Save conversation history to JSON file."""
        with open(filepath, 'w') as f:
            json.dump(self.messages, f, indent=2)
        print(f"✅ Conversation saved to {filepath}")

    def load_conversation(self, filepath: str):
        """Load conversation history from JSON file."""
        with open(filepath, 'r') as f:
            self.messages = json.load(f)
        print(f"✅ Conversation loaded from {filepath}")


def show_help():
    """Display usage help."""
    help_text = """
📖 TIME CLOTHING BI ASSISTANT - USAGE GUIDE
============================================

AVAILABLE COMMANDS:
  help              - Show this help message
  exit / quit       - End the session
  reset             - Clear conversation history
  save <filename>   - Save conversation to JSON file
  load <filename>   - Load conversation from JSON file

EXAMPLE QUERIES:

Report Generation:
  • "Generate a debtors analysis report"
  • "Create a production scheduling report"
  • "Run the cross-domain analysis"
  • "Analyze delivery date estimation"
  • "Generate all reports" (will generate multiple)

Quick Data Questions:
  • "How many orders do we have?"
  • "Which customers are over their credit limit?"
  • "What's the average production time?"
  • "Are there any delayed orders?"
  • "Who are our top 10 customers?"

Report Organization:
  • "Organize the reports"
  • "Clean up the output folder"
  • "Create documentation structure"

Multi-step Requests:
  • "Generate a debtors report and then organize all outputs"
  • "Analyze production and tell me the top 3 bottlenecks"

============================================
"""
    print(help_text)


def main():
    """Main interactive loop."""
    # Ask user if they want to enable reflection
    print("\n🔄 Agentic Reflection")
    print("-" * 60)
    print("Reflection improves answer quality through iterative refinement,")
    print("but takes longer. Disable for faster responses.")
    print("-" * 60)

    reflection_choice = input("Enable reflection for ad-hoc queries? (y/n) [default: n]: ").strip().lower()
    enable_reflection = reflection_choice in ['y', 'yes']

    # Initialize agent with user's reflection preference
    agent = TimeClothingAgent(model="openai/gpt-4o", enable_reflection=enable_reflection)

    print("\nReady! Ask me anything about Time Clothing's business data.\n")

    while True:
        try:
            # Get user input
            user_input = input("\n👤 You: ").strip()

            # Handle empty input
            if not user_input:
                continue

            # Handle special commands
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("\n👋 Goodbye! Thank you for using Time Clothing BI Assistant.")
                break

            if user_input.lower() == 'help':
                show_help()
                continue

            if user_input.lower() == 'reset':
                agent.reset_conversation()
                continue

            if user_input.lower().startswith('save '):
                filename = user_input[5:].strip()
                agent.save_conversation(filename)
                continue

            if user_input.lower().startswith('load '):
                filename = user_input[5:].strip()
                agent.load_conversation(filename)
                continue

            # Process the query
            print("\n🤖 Assistant: ", end="", flush=True)
            response = agent.chat(user_input)
            print(response)

        except KeyboardInterrupt:
            print("\n\n👋 Goodbye! Thank you for using Time Clothing BI Assistant.")
            break
        except Exception as e:
            print(f"\n❌ Unexpected error: {str(e)}")
            print("Type 'help' for usage information or 'exit' to quit.")


if __name__ == "__main__":
    main()
