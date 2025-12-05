"""
Daily Report Module - Lambda Compatible
Refactored from analyses/daily_delivery_report.py for use in AWS Lambda
"""

import os
import sys
import pandas as pd
from datetime import datetime
from pathlib import Path


def generate_daily_delivery_report(output_dir: str = '/tmp') -> str:
    """
    Generate daily delivery report PDF.

    Args:
        output_dir: Directory to save PDF (default: /tmp for Lambda)

    Returns:
        str: Path to generated PDF file
    """
    # Import the main report function from analyses
    # This assumes analyses folder is uploaded with Lambda or in a layer

    try:
        # Try to import from analyses package
        sys.path.insert(0, '/var/task/analyses')
        from daily_delivery_report import main as generate_report

        # Run report generation
        # NOTE: You'll need to modify daily_delivery_report.py to accept output_dir parameter
        # For now, this is a placeholder implementation

        pdf_path = os.path.join(output_dir, 'daily_delivery_report.pdf')

        # Call the actual report generation
        # This requires refactoring daily_delivery_report.py
        # For demonstration, showing the interface:

        generate_report(output_dir=output_dir)

        return pdf_path

    except ImportError:
        # Fallback: Create a simple report using ReportLab directly
        return generate_simple_report(output_dir)


def generate_simple_report(output_dir: str) -> str:
    """
    Generate a simplified report if full analysis module not available.
    This is a fallback for Lambda deployment.
    """
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from reportlab.lib.units import inch

    pdf_path = os.path.join(output_dir, 'daily_delivery_report.pdf')

    # Create PDF
    doc = SimpleDocTemplate(pdf_path, pagesize=letter)
    elements = []
    styles = getSampleStyleSheet()

    # Title
    title = Paragraph("<b>Daily Delivery Report (Simplified)</b>", styles['Title'])
    elements.append(title)
    elements.append(Spacer(1, 0.3 * inch))

    # Load orders data
    try:
        orders = pd.read_csv('/tmp/orders.csv', encoding='utf-8', low_memory=False)

        # Summary statistics
        total_orders = len(orders)
        incomplete_orders = len(orders[orders['Status'] < 20])

        summary_text = f"""
        <b>Report Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}<br/>
        <b>Total Orders:</b> {total_orders:,}<br/>
        <b>Incomplete Orders:</b> {incomplete_orders:,}<br/>
        """

        summary = Paragraph(summary_text, styles['Normal'])
        elements.append(summary)
        elements.append(Spacer(1, 0.3 * inch))

        # Top 10 incomplete orders by status
        incomplete = orders[orders['Status'] < 20].nlargest(10, 'Status')

        if not incomplete.empty:
            # Create table
            table_data = [['Order ID', 'Customer', 'Status', 'Order Date']]

            for _, row in incomplete.iterrows():
                table_data.append([
                    str(row.get('OrderID', '')),
                    str(row.get('Customer', ''))[:20],  # Truncate long names
                    str(row.get('Status', '')),
                    str(row.get('OrderDate', ''))
                ])

            table = Table(table_data, colWidths=[2 * inch, 3 * inch, 1 * inch, 1.5 * inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ff6600')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))

            elements.append(Paragraph("<b>Top 10 Incomplete Orders</b>", styles['Heading2']))
            elements.append(Spacer(1, 0.2 * inch))
            elements.append(table)

    except Exception as e:
        error_text = f"<b>Error loading data:</b> {str(e)}"
        elements.append(Paragraph(error_text, styles['Normal']))

    # Build PDF
    doc.build(elements)

    print(f"Simple report generated: {pdf_path}")
    return pdf_path


# NOTE: For production, you should refactor analyses/daily_delivery_report.py
# to be importable as a module with a function like:
#
# def generate_report(csv_dir='/tmp', output_dir='/tmp'):
#     """Generate daily delivery report from CSVs in csv_dir, save to output_dir."""
#     # Load CSVs
#     # Run analysis
#     # Generate PDF
#     # Return PDF path
