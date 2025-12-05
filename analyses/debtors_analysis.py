"""
Debtors Analysis for Time Clothing

Analyzes customer credit utilization, identifies risk accounts,
and generates aging statistics for accounts receivable management.

Phase 1 of Time Clothing Business Analysis System
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import logging
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server environments

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEBTORS_CSV = PROJECT_ROOT / "csvs" / "reference" / "master_data" / "debtors_master_file_listing.csv"
OUTPUT_DIR = Path(__file__).parent / "output"


def load_debtors_data():
    """
    Load and clean debtors master file.

    Returns:
        pd.DataFrame: Cleaned debtors data with numeric columns properly typed

    Raises:
        FileNotFoundError: If debtors CSV file doesn't exist
    """
    if not DEBTORS_CSV.exists():
        raise FileNotFoundError(f"Debtors file not found: {DEBTORS_CSV}")

    logger.info(f"Loading debtors data from {DEBTORS_CSV}")

    # Load CSV with encoding handling for special characters
    try:
        df = pd.read_csv(DEBTORS_CSV, encoding='utf-8')
    except UnicodeDecodeError:
        # Try with latin-1 encoding if utf-8 fails
        logger.warning("UTF-8 encoding failed, trying latin-1")
        df = pd.read_csv(DEBTORS_CSV, encoding='latin-1')

    logger.info(f"Loaded {len(df)} debtor records")
    logger.info(f"Columns: {df.columns.tolist()}")

    # Identify balance, credit limit, and days columns
    # Handle various possible column names
    balance_cols = [col for col in df.columns if 'balance' in col.lower()]
    credit_cols = [col for col in df.columns if 'credit' in col.lower() and 'limit' in col.lower()]
    days_cols = [col for col in df.columns if 'days' in col.lower() and ('pay' in col.lower() or 'average' in col.lower())]

    if not balance_cols:
        raise ValueError("Could not find Balance column")
    if not credit_cols:
        raise ValueError("Could not find Credit Limit column")

    # Use first match for each
    balance_col = balance_cols[0]
    credit_col = credit_cols[0]
    days_col = days_cols[0] if days_cols else None

    # Rename to standard names
    df = df.rename(columns={
        balance_col: 'Balance',
        credit_col: 'Credit_Limit'
    })

    if days_col:
        df = df.rename(columns={days_col: 'Avg_Days_Pay'})
    else:
        # If no days column, create placeholder
        df['Avg_Days_Pay'] = 0

    # Convert to numeric, coercing errors
    df['Balance'] = pd.to_numeric(df['Balance'], errors='coerce')
    df['Credit_Limit'] = pd.to_numeric(df['Credit_Limit'], errors='coerce')
    df['Avg_Days_Pay'] = pd.to_numeric(df['Avg_Days_Pay'], errors='coerce')

    # Fill NaN with 0 for numeric calculations
    df['Balance'] = df['Balance'].fillna(0)
    df['Credit_Limit'] = df['Credit_Limit'].fillna(0)
    df['Avg_Days_Pay'] = df['Avg_Days_Pay'].fillna(0)

    logger.info(f"Data cleaning complete. Columns standardized.")

    return df


def calculate_credit_utilization(df):
    """
    Calculate credit utilization percentage for each debtor.

    Args:
        df (pd.DataFrame): DataFrame with Balance and Credit_Limit columns

    Returns:
        pd.DataFrame: Original DataFrame with Credit_Used_Pct column added
    """
    # Make a copy to avoid modifying original
    result = df.copy()

    # Calculate percentage, handling division by zero
    # When credit limit is 0, set percentage to NaN
    result['Credit_Used_Pct'] = np.where(
        result['Credit_Limit'] > 0,
        (result['Balance'] / result['Credit_Limit'] * 100).round(2),
        np.nan
    )

    logger.info("Credit utilization calculated")

    return result


def classify_risk(row):
    """
    Classify customer risk based on credit utilization.

    Risk Categories:
    - Over Limit: Credit used > 100%
    - Near Limit: 90% <= Credit used <= 100%
    - Within Limit: Credit used < 90%
    - No Credit Limit: Credit limit is 0 or NaN

    Args:
        row (pd.Series): Row with Credit_Limit and Credit_Used_Pct

    Returns:
        str: Risk category
    """
    credit_limit = row['Credit_Limit']
    credit_pct = row['Credit_Used_Pct']

    # Check for no credit limit first
    if pd.isna(credit_limit) or credit_limit == 0:
        return 'No Credit Limit'

    # Check if percentage is NaN (shouldn't happen if limit > 0, but be safe)
    if pd.isna(credit_pct):
        return 'No Credit Limit'

    # Classify based on percentage
    if credit_pct > 100:
        return 'Over Limit'
    elif credit_pct >= 90:
        return 'Near Limit'
    else:
        return 'Within Limit'


def generate_top_customers(df, top_n=10):
    """
    Generate list of top N customers by balance.

    Args:
        df (pd.DataFrame): Debtors DataFrame with Balance and Risk_Category
        top_n (int): Number of top customers to return (default: 10)

    Returns:
        pd.DataFrame: Top N customers sorted by balance descending
    """
    # Filter for customers with positive balance
    active = df[df['Balance'] > 0].copy()

    # Sort by balance descending
    top = active.nlargest(top_n, 'Balance')

    logger.info(f"Generated top {top_n} customers by balance")

    return top


def generate_overlimit_accounts(df):
    """
    Generate list of accounts over their credit limit.

    Args:
        df (pd.DataFrame): Debtors DataFrame with Risk_Category

    Returns:
        pd.DataFrame: Over-limit accounts
    """
    overlimit = df[df['Risk_Category'] == 'Over Limit'].copy()

    logger.info(f"Found {len(overlimit)} over-limit accounts")

    return overlimit


def generate_nearlimit_accounts(df):
    """
    Generate list of accounts near their credit limit (90-100%).

    Args:
        df (pd.DataFrame): Debtors DataFrame with Risk_Category

    Returns:
        pd.DataFrame: Near-limit accounts
    """
    nearlimit = df[df['Risk_Category'] == 'Near Limit'].copy()

    logger.info(f"Found {len(nearlimit)} near-limit accounts")

    return nearlimit


def generate_zerocredit_accounts(df):
    """
    Generate list of accounts with balance but no credit limit set.

    Args:
        df (pd.DataFrame): Debtors DataFrame with Risk_Category and Balance

    Returns:
        pd.DataFrame: Zero-credit-limit accounts with positive balance
    """
    zerocredit = df[
        (df['Risk_Category'] == 'No Credit Limit') &
        (df['Balance'] > 0)
    ].copy()

    logger.info(f"Found {len(zerocredit)} accounts with balance but no credit limit")

    return zerocredit


def calculate_aging_statistics(df):
    """
    Calculate aging statistics for days to pay.

    Args:
        df (pd.DataFrame): Debtors DataFrame with Avg_Days_Pay

    Returns:
        dict: Dictionary with mean, median, min, max days
    """
    # Filter for active debtors (positive balance) and positive days
    active = df[(df['Balance'] > 0) & (df['Avg_Days_Pay'] > 0)]

    if len(active) == 0:
        logger.warning("No active debtors with payment history")
        return {'mean': 0, 'median': 0, 'min': 0, 'max': 0}

    stats = {
        'mean': active['Avg_Days_Pay'].mean(),
        'median': active['Avg_Days_Pay'].median(),
        'min': active['Avg_Days_Pay'].min(),
        'max': active['Avg_Days_Pay'].max()
    }

    logger.info(f"Aging statistics calculated: Mean={stats['mean']:.1f} days")

    return stats


def print_report_section(title, df, columns=None):
    """
    Print a formatted report section.

    Args:
        title (str): Section title
        df (pd.DataFrame): Data to display
        columns (list): Columns to display (None = all)
    """
    print("\n" + "=" * 80)
    print(f" {title}")
    print("=" * 80)

    if len(df) == 0:
        print("No records found.")
        return

    if columns:
        display_df = df[columns]
    else:
        display_df = df

    print(display_df.to_string(index=False))
    print(f"\nTotal records: {len(df)}")


def save_report_to_csv(df, filename):
    """
    Save report DataFrame to CSV in output directory.

    Args:
        df (pd.DataFrame): Data to save
        filename (str): Output filename
    """
    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / filename
    df.to_csv(output_path, index=False)

    logger.info(f"Saved report to {output_path}")


def create_risk_matrix_dashboard(df):
    """
    Create a professional risk matrix dashboard with traffic light indicators.

    Args:
        df (pd.DataFrame): Debtors DataFrame with Risk_Category column

    Returns:
        str: Path to saved chart image
    """
    # Filter for active debtors only
    active = df[df['Balance'] > 0].copy()

    # Count by risk category
    risk_counts = active['Risk_Category'].value_counts()
    total_active = len(active)

    # Calculate balances by category
    risk_balances = active.groupby('Risk_Category')['Balance'].sum()

    # Define categories in order
    categories = ['Over Limit', 'Near Limit', 'Within Limit', 'No Credit Limit']
    colors = ['#e74c3c', '#f39c12', '#2ecc71', '#95a5a6']  # Red, Orange, Green, Gray
    icons = ['🔴', '🟠', '🟢', '⚪']
    actions = ['Immediate action required', 'Monitor closely', 'Normal operations', 'Setup required - highest risk']

    # Create figure with specific size
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis('off')

    # Title
    ax.text(5, 9.5, 'CREDIT RISK DASHBOARD',
            fontsize=18, weight='bold', ha='center', va='top',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='#34495e', edgecolor='none', alpha=0.9),
            color='white')

    # Draw each risk category box
    y_start = 8
    box_height = 1.5

    for i, (category, color, icon, action) in enumerate(zip(categories, colors, icons, actions)):
        y = y_start - (i * box_height)

        count = risk_counts.get(category, 0)
        balance = risk_balances.get(category, 0)
        pct = (count / total_active * 100) if total_active > 0 else 0

        # Draw background box
        rect = plt.Rectangle((0.5, y - 1.2), 9, 1.1,
                            facecolor=color, alpha=0.15, edgecolor=color, linewidth=2)
        ax.add_patch(rect)

        # Category label with icon
        ax.text(1, y - 0.3, f"{icon} {category.upper()}",
                fontsize=12, weight='bold', va='top', color=color)

        # Statistics
        ax.text(1, y - 0.7, f"{pct:.1f}%  |  {count} accounts  |  R {balance:,.0f}",
                fontsize=10, va='top', color='#2c3e50')

        # Action guidance
        ax.text(1, y - 1.0, action,
                fontsize=9, va='top', style='italic', color='#7f8c8d')

    # Summary footer
    ax.text(5, 0.8, f'Total Active Debtors: {total_active:,}  |  Total Outstanding: R {active["Balance"].sum():,.0f}',
            fontsize=11, weight='bold', ha='center', va='top',
            bbox=dict(boxstyle='round,pad=0.4', facecolor='#ecf0f1', edgecolor='#bdc3c7'),
            color='#2c3e50')

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'risk_matrix_dashboard.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    logger.info(f"Saved risk matrix dashboard to {chart_path}")

    return str(chart_path)


def create_risk_waterfall_chart(df):
    """
    Create a waterfall chart showing outstanding balance by risk category.

    Args:
        df (pd.DataFrame): Debtors DataFrame with Risk_Category and Balance

    Returns:
        str: Path to saved chart image
    """
    # Filter for active debtors only
    active = df[df['Balance'] > 0].copy()

    # Calculate balances by category (in order of risk severity)
    categories = ['Within Limit', 'Near Limit', 'Over Limit', 'No Credit Limit']
    colors_map = {
        'Within Limit': '#2ecc71',
        'Near Limit': '#f39c12',
        'Over Limit': '#e74c3c',
        'No Credit Limit': '#95a5a6'
    }

    balances = []
    for cat in categories:
        bal = active[active['Risk_Category'] == cat]['Balance'].sum()
        balances.append(bal)

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))

    # Calculate cumulative positions for waterfall
    cumulative = [0]
    for i, bal in enumerate(balances):
        cumulative.append(cumulative[-1] + bal)

    # Draw waterfall bars
    bar_width = 0.6
    x_positions = range(len(categories))

    for i, (cat, bal) in enumerate(zip(categories, balances)):
        color = colors_map[cat]

        # Draw bar from cumulative base
        bar = ax.bar(i, bal, bar_width, bottom=cumulative[i],
                    color=color, alpha=0.8, edgecolor=color, linewidth=2)

        # Add value label on bar
        ax.text(i, cumulative[i] + bal/2, f'R {bal/1e6:.1f}M\n({bal/sum(balances)*100:.1f}%)',
                ha='center', va='center', fontsize=10, weight='bold', color='white')

        # Draw connecting line to next bar
        if i < len(categories) - 1:
            ax.plot([i + bar_width/2, i + 1 - bar_width/2],
                   [cumulative[i+1], cumulative[i+1]],
                   'k--', linewidth=1, alpha=0.3)

    # Total line at top
    total = sum(balances)
    ax.axhline(y=total, color='#2c3e50', linestyle='-', linewidth=2, alpha=0.5)
    ax.text(len(categories) - 0.5, total + total*0.02,
            f'Total: R {total/1e6:.1f}M',
            fontsize=11, weight='bold', color='#2c3e50')

    # Formatting
    ax.set_xticks(x_positions)
    ax.set_xticklabels(categories, fontsize=11, rotation=15, ha='right')
    ax.set_ylabel('Outstanding Balance (R)', fontsize=11, weight='bold')
    ax.set_title('Outstanding Balance by Risk Category', fontsize=14, weight='bold', pad=20)

    # Format y-axis as millions
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'R {x/1e6:.1f}M'))

    # Add grid
    ax.grid(axis='y', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    # Remove top and right spines
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    plt.tight_layout()
    chart_path = OUTPUT_DIR / 'risk_waterfall.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved risk waterfall chart to {chart_path}")

    return str(chart_path)


def create_top_debtors_chart(top10):
    """
    Create a horizontal bar chart showing top 10 debtors by balance.

    Args:
        top10 (pd.DataFrame): Top 10 debtors DataFrame

    Returns:
        str: Path to saved chart image
    """
    # Get account identifier column
    account_col = None
    for col in top10.columns:
        if 'account' in col.lower() or 'code' in col.lower() or 'alpha' in col.lower():
            account_col = col
            break

    if account_col is None:
        # Use index if no account column found
        labels = [f"Customer {i+1}" for i in range(len(top10))]
    else:
        labels = top10[account_col].astype(str).tolist()

    balances = top10['Balance'].tolist()

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))

    # Create horizontal bar chart
    bars = ax.barh(range(len(labels)), balances, color='#3498db')

    # Color code by risk
    if 'Risk_Category' in top10.columns:
        colors_map = {
            'Within Limit': '#2ecc71',
            'Near Limit': '#f39c12',
            'Over Limit': '#e74c3c',
            'No Credit Limit': '#95a5a6'
        }
        for i, (bar, risk) in enumerate(zip(bars, top10['Risk_Category'])):
            bar.set_color(colors_map.get(risk, '#3498db'))

    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    ax.set_xlabel('Balance (R)', fontsize=11)
    ax.set_title('Top 10 Debtors by Outstanding Balance', fontsize=14, weight='bold', pad=20)

    # Add value labels on bars
    for i, (bar, val) in enumerate(zip(bars, balances)):
        width = bar.get_width()
        ax.text(width, bar.get_y() + bar.get_height()/2,
                f' R{val:,.0f}',
                ha='left', va='center', fontsize=9)

    # Invert y-axis so highest is on top
    ax.invert_yaxis()

    plt.tight_layout()

    # Save chart
    chart_path = OUTPUT_DIR / 'top_debtors.png'
    plt.savefig(chart_path, dpi=150, bbox_inches='tight')
    plt.close()

    logger.info(f"Saved top debtors chart to {chart_path}")

    return str(chart_path)


def generate_pdf_report(df, top10, overlimit, nearlimit, zerocredit, stats):
    """
    Generate a comprehensive PDF report with all debtors analysis results.

    Args:
        df (pd.DataFrame): Full debtors DataFrame
        top10 (pd.DataFrame): Top 10 debtors
        overlimit (pd.DataFrame): Over-limit accounts
        nearlimit (pd.DataFrame): Near-limit accounts
        zerocredit (pd.DataFrame): Zero-credit-limit accounts
        stats (dict): Aging statistics
    """
    # Create output directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # PDF file path
    pdf_path = OUTPUT_DIR / f'debtors_analysis_report_{datetime.now().strftime("%Y%m%d")}.pdf'

    logger.info(f"Generating PDF report: {pdf_path}")

    # Create PDF document
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        rightMargin=0.75*inch,
        leftMargin=0.75*inch,
        topMargin=0.75*inch,
        bottomMargin=0.75*inch
    )

    # Container for PDF elements
    elements = []

    # Define styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#34495e'),
        spaceAfter=12,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )

    subheading_style = ParagraphStyle(
        'CustomSubHeading',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=colors.HexColor('#7f8c8d'),
        spaceAfter=10,
        fontName='Helvetica-Bold'
    )

    normal_style = styles['Normal']

    # Title
    title = Paragraph("Debtors Analysis Report", title_style)
    elements.append(title)

    # Report date
    date_text = Paragraph(
        f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        normal_style
    )
    elements.append(date_text)
    elements.append(Spacer(1, 0.3*inch))

    # Executive Summary
    elements.append(Paragraph("Executive Summary", heading_style))

    active_debtors = len(df[df['Balance'] > 0])
    total_outstanding = df[df['Balance'] > 0]['Balance'].sum()

    summary_data = [
        ['Metric', 'Value'],
        ['Total Customer Records', f"{len(df):,}"],
        ['Active Debtors (Balance > 0)', f"{active_debtors:,}"],
        ['Total Outstanding Balance', f"R {total_outstanding:,.2f}"],
        ['Over-Limit Accounts', f"{len(overlimit):,}"],
        ['Near-Limit Accounts (90-100%)', f"{len(nearlimit):,}"],
        ['No Credit Limit Set', f"{len(zerocredit):,}"],
        ['Average Days to Pay', f"{stats['mean']:.1f} days"],
    ]

    summary_table = Table(summary_data, colWidths=[3.5*inch, 2.5*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (1, 1), (1, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
    ]))

    elements.append(summary_table)
    elements.append(Spacer(1, 0.3*inch))

    # Create charts
    risk_dashboard_path = create_risk_matrix_dashboard(df)
    risk_waterfall_path = create_risk_waterfall_chart(df)
    top_debtors_chart_path = create_top_debtors_chart(top10)

    # Add risk matrix dashboard
    elements.append(Paragraph("Credit Risk Dashboard", heading_style))
    elements.append(Spacer(1, 0.1*inch))

    if Path(risk_dashboard_path).exists():
        img = Image(risk_dashboard_path, width=6.5*inch, height=3.9*inch)
        elements.append(img)
        elements.append(Spacer(1, 0.2*inch))

    # Add risk waterfall chart
    elements.append(Paragraph("Financial Impact by Risk Category", heading_style))
    elements.append(Spacer(1, 0.1*inch))

    if Path(risk_waterfall_path).exists():
        img = Image(risk_waterfall_path, width=6*inch, height=3.6*inch)
        elements.append(img)
        elements.append(Spacer(1, 0.2*inch))

    # Add top debtors chart
    elements.append(Paragraph("Top 10 Debtors by Outstanding Balance", heading_style))
    elements.append(Spacer(1, 0.1*inch))

    if Path(top_debtors_chart_path).exists():
        img = Image(top_debtors_chart_path, width=6*inch, height=3.6*inch)
        elements.append(img)

    # Page break before detailed analysis
    elements.append(PageBreak())

    # Critical Accounts Section
    elements.append(Paragraph("Critical Risk Accounts", heading_style))

    if len(overlimit) > 0:
        elements.append(Paragraph(
            f"<b>{len(overlimit)}</b> accounts have exceeded their credit limits. Immediate action required.",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Get display columns
        display_cols = []
        for col in overlimit.columns:
            if any(keyword in col.lower() for keyword in ['account', 'code', 'name']):
                display_cols.append(col)
                if len(display_cols) >= 2:
                    break
        display_cols.extend(['Balance', 'Credit_Limit', 'Credit_Used_Pct'])
        display_cols = [col for col in display_cols if col in overlimit.columns]

        # Create table data
        overlimit_display = overlimit[display_cols].head(10).copy()

        # Format numbers
        if 'Balance' in overlimit_display.columns:
            overlimit_display['Balance'] = overlimit_display['Balance'].apply(lambda x: f"R {x:,.0f}")
        if 'Credit_Limit' in overlimit_display.columns:
            overlimit_display['Credit_Limit'] = overlimit_display['Credit_Limit'].apply(lambda x: f"R {x:,.0f}")
        if 'Credit_Used_Pct' in overlimit_display.columns:
            overlimit_display['Credit_Used_Pct'] = overlimit_display['Credit_Used_Pct'].apply(lambda x: f"{x:.1f}%")

        table_data = [overlimit_display.columns.tolist()] + overlimit_display.values.tolist()

        overlimit_table = Table(table_data)
        overlimit_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))

        elements.append(overlimit_table)
    else:
        elements.append(Paragraph(
            "✓ No accounts currently over their credit limits.",
            normal_style
        ))

    elements.append(Spacer(1, 0.3*inch))

    # Warning Accounts Section
    elements.append(Paragraph("Warning: Near-Limit Accounts", heading_style))

    if len(nearlimit) > 0:
        elements.append(Paragraph(
            f"<b>{len(nearlimit)}</b> accounts are using 90-100% of their credit limits. Monitor closely.",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Get display columns
        display_cols = []
        for col in nearlimit.columns:
            if any(keyword in col.lower() for keyword in ['account', 'code', 'name']):
                display_cols.append(col)
                if len(display_cols) >= 2:
                    break
        display_cols.extend(['Balance', 'Credit_Limit', 'Credit_Used_Pct'])
        display_cols = [col for col in display_cols if col in nearlimit.columns]

        # Create table data
        nearlimit_display = nearlimit[display_cols].head(10).copy()

        # Format numbers
        if 'Balance' in nearlimit_display.columns:
            nearlimit_display['Balance'] = nearlimit_display['Balance'].apply(lambda x: f"R {x:,.0f}")
        if 'Credit_Limit' in nearlimit_display.columns:
            nearlimit_display['Credit_Limit'] = nearlimit_display['Credit_Limit'].apply(lambda x: f"R {x:,.0f}")
        if 'Credit_Used_Pct' in nearlimit_display.columns:
            nearlimit_display['Credit_Used_Pct'] = nearlimit_display['Credit_Used_Pct'].apply(lambda x: f"{x:.1f}%")

        table_data = [nearlimit_display.columns.tolist()] + nearlimit_display.values.tolist()

        nearlimit_table = Table(table_data)
        nearlimit_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f39c12')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))

        elements.append(nearlimit_table)
    else:
        elements.append(Paragraph(
            "✓ No accounts currently in the warning zone.",
            normal_style
        ))

    elements.append(Spacer(1, 0.3*inch))

    # Policy Gap Section
    elements.append(Paragraph("Policy Gap: No Credit Limits", heading_style))

    if len(zerocredit) > 0:
        elements.append(Paragraph(
            f"<b>{len(zerocredit)}</b> accounts have outstanding balances but no credit limits set. Credit policy review recommended.",
            normal_style
        ))
        elements.append(Spacer(1, 0.1*inch))

        # Show count only if many, or top 5 if few
        if len(zerocredit) <= 5:
            # Get display columns
            display_cols = []
            for col in zerocredit.columns:
                if any(keyword in col.lower() for keyword in ['account', 'code', 'name']):
                    display_cols.append(col)
                    if len(display_cols) >= 2:
                        break
            display_cols.append('Balance')
            display_cols = [col for col in display_cols if col in zerocredit.columns]

            # Create table data
            zerocredit_display = zerocredit[display_cols].head(5).copy()

            # Format numbers
            if 'Balance' in zerocredit_display.columns:
                zerocredit_display['Balance'] = zerocredit_display['Balance'].apply(lambda x: f"R {x:,.0f}")

            table_data = [zerocredit_display.columns.tolist()] + zerocredit_display.values.tolist()

            zerocredit_table = Table(table_data)
            zerocredit_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#95a5a6')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ]))

            elements.append(zerocredit_table)
    else:
        elements.append(Paragraph(
            "✓ All accounts with balances have credit limits set.",
            normal_style
        ))

    elements.append(Spacer(1, 0.3*inch))

    # Aging Analysis Section - wrap in KeepTogether to prevent page break
    aging_section = []

    aging_section.append(Paragraph("Payment Aging Analysis", heading_style))
    aging_section.append(Spacer(1, 0.1*inch))

    aging_data = [
        ['Metric', 'Value', 'Benchmark'],
        ['Mean Days to Pay', f"{stats['mean']:.1f} days", '45 days'],
        ['Median Days to Pay', f"{stats['median']:.1f} days", '40 days'],
        ['Fastest Payer', f"{stats['min']:.0f} days", '7-14 days'],
        ['Slowest Payer', f"{stats['max']:.0f} days", '90-120 days'],
    ]

    aging_table = Table(aging_data, colWidths=[2*inch, 2*inch, 2*inch])
    aging_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#16a085')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (1, 1), (1, -1), 'CENTER'),
        ('ALIGN', (2, 1), (2, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 11),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
    ]))

    aging_section.append(aging_table)
    aging_section.append(Spacer(1, 0.2*inch))

    # Interpretation
    if stats['mean'] > 60:
        interpretation = "⚠️ <b>Action Required:</b> Average collection time exceeds industry benchmark. Consider implementing payment reminders and reviewing credit terms."
    elif stats['mean'] > 45:
        interpretation = "ℹ️ <b>Monitor:</b> Average collection time is slightly above benchmark. Review collections processes."
    else:
        interpretation = "✓ <b>Good Performance:</b> Average collection time is within or below industry benchmark."

    aging_section.append(Paragraph(interpretation, normal_style))

    # Keep the entire aging analysis section together
    elements.append(KeepTogether(aging_section))

    # Build PDF
    doc.build(elements)

    logger.info(f"✓ PDF report generated: {pdf_path}")

    return str(pdf_path)


def main():
    """
    Main execution function for debtors analysis.

    Runs complete analysis and generates reports.
    """
    logger.info("=" * 80)
    logger.info("DEBTORS ANALYSIS - Time Clothing")
    logger.info(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 80)

    try:
        # Step 1: Load data
        df = load_debtors_data()

        # Step 2: Calculate credit utilization
        df = calculate_credit_utilization(df)

        # Step 3: Classify risk
        df['Risk_Category'] = df.apply(classify_risk, axis=1)

        # Step 4: Generate reports
        logger.info("\nGenerating reports...")

        # 4.1 Top 10 customers
        top10 = generate_top_customers(df)

        # Determine which columns to display
        display_cols = []
        for col in df.columns:
            if any(keyword in col.lower() for keyword in ['account', 'code', 'name', 'debtor']):
                display_cols.append(col)
                if len(display_cols) >= 2:  # Get first 2 identifier columns
                    break

        display_cols.extend(['Balance', 'Credit_Limit', 'Credit_Used_Pct', 'Risk_Category'])
        display_cols = [col for col in display_cols if col in top10.columns]

        print_report_section("TOP 10 CUSTOMERS BY BALANCE", top10, display_cols)
        save_report_to_csv(top10, 'debtors_top10.csv')

        # 4.2 Over-limit accounts
        overlimit = generate_overlimit_accounts(df)
        print_report_section("OVER-LIMIT ACCOUNTS (CRITICAL RISK)", overlimit, display_cols)
        save_report_to_csv(overlimit, 'debtors_overlimit.csv')

        # 4.3 Near-limit accounts
        nearlimit = generate_nearlimit_accounts(df)
        print_report_section("NEAR-LIMIT ACCOUNTS (WARNING - 90-100%)", nearlimit, display_cols)
        save_report_to_csv(nearlimit, 'debtors_nearlimit.csv')

        # 4.4 Zero credit limit accounts
        zerocredit = generate_zerocredit_accounts(df)
        print_report_section("ACCOUNTS WITH BALANCE BUT NO CREDIT LIMIT", zerocredit, display_cols)
        save_report_to_csv(zerocredit, 'debtors_zerocredit.csv')

        # 4.5 Aging statistics
        stats = calculate_aging_statistics(df)

        print("\n" + "=" * 80)
        print(" AGING STATISTICS (Days to Pay)")
        print("=" * 80)
        print(f"  Mean:   {stats['mean']:>8.1f} days")
        print(f"  Median: {stats['median']:>8.1f} days")
        print(f"  Min:    {stats['min']:>8.0f} days")
        print(f"  Max:    {stats['max']:>8.0f} days")
        print("=" * 80)

        # Save summary statistics
        summary_df = pd.DataFrame([{
            'Metric': 'Total Customer Records',
            'Value': len(df)
        }, {
            'Metric': 'Active Debtors (Balance > 0)',
            'Value': len(df[df['Balance'] > 0])
        }, {
            'Metric': 'Over-Limit Accounts',
            'Value': len(overlimit)
        }, {
            'Metric': 'Near-Limit Accounts',
            'Value': len(nearlimit)
        }, {
            'Metric': 'Zero-Credit-Limit Accounts',
            'Value': len(zerocredit)
        }, {
            'Metric': 'Avg Days to Pay',
            'Value': f"{stats['mean']:.1f}"
        }])

        save_report_to_csv(summary_df, 'debtors_summary.csv')

        logger.info("\nAnalysis complete. CSV reports saved to analyses/output/")

        # Generate PDF report
        logger.info("\nGenerating PDF report...")
        pdf_path = generate_pdf_report(df, top10, overlimit, nearlimit, zerocredit, stats)
        logger.info(f"\n✓ PDF report saved: {pdf_path}")

        # Validation checks
        print("\n" + "=" * 80)
        print(" VALIDATION CHECKS")
        print("=" * 80)

        # Check top debtor
        if len(top10) > 0:
            top_debtor = top10.iloc[0]
            account_col = [col for col in top_debtor.index if 'account' in col.lower() or 'code' in col.lower()][0]
            print(f"✓ Top debtor: {top_debtor[account_col]} (Balance: {top_debtor['Balance']:,.0f})")

        print(f"✓ Over-limit accounts: {len(overlimit)}")
        print(f"✓ Average days to pay: {stats['mean']:.1f}")

        # Expected values from client data
        print("\nExpected validation metrics:")
        print("  - Top debtor: BIS002 Metaversel CC (~602,209)")
        print("  - Over-limit accounts: ~4")
        print("  - Average days to pay: ~46.8")

    except Exception as e:
        logger.error(f"Error during analysis: {e}", exc_info=True)
        raise


if __name__ == '__main__':
    main()
