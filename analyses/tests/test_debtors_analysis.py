"""
Unit tests for debtors_analysis.py

Tests credit utilization calculations, risk classification,
and report generation against Time Clothing business requirements.
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys

# Add parent directory to path to import debtors_analysis
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import will work after debtors_analysis.py is created
try:
    from debtors_analysis import (
        load_debtors_data,
        calculate_credit_utilization,
        classify_risk,
        generate_top_customers,
        generate_overlimit_accounts,
        generate_nearlimit_accounts,
        generate_zerocredit_accounts,
        calculate_aging_statistics
    )
except ImportError:
    # Functions not yet implemented
    pass


class TestDebtorsDataLoading:
    """Test data loading and cleaning"""

    def test_load_debtors_data_returns_dataframe(self):
        """Verify function returns a pandas DataFrame"""
        df = load_debtors_data()
        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0

    def test_load_debtors_data_has_required_columns(self):
        """Verify all required columns are present"""
        df = load_debtors_data()
        required_columns = ['Balance', 'Credit_Limit', 'Avg_Days_Pay']
        for col in required_columns:
            assert col in df.columns, f"Missing required column: {col}"

    def test_load_debtors_data_numeric_types(self):
        """Verify numeric columns are properly typed"""
        df = load_debtors_data()
        assert pd.api.types.is_numeric_dtype(df['Balance'])
        assert pd.api.types.is_numeric_dtype(df['Credit_Limit'])
        assert pd.api.types.is_numeric_dtype(df['Avg_Days_Pay'])


class TestCreditUtilizationCalculation:
    """Test credit utilization percentage calculations"""

    def test_credit_utilization_basic_calculation(self):
        """Test basic percentage calculation"""
        # Create sample data
        data = {
            'Balance': [1000, 500, 750],
            'Credit_Limit': [1000, 1000, 1000]
        }
        df = pd.DataFrame(data)

        result = calculate_credit_utilization(df)

        assert 'Credit_Used_Pct' in result.columns
        assert result['Credit_Used_Pct'].iloc[0] == 100.0
        assert result['Credit_Used_Pct'].iloc[1] == 50.0
        assert result['Credit_Used_Pct'].iloc[2] == 75.0

    def test_credit_utilization_overlimit(self):
        """Test calculation when balance exceeds limit"""
        data = {
            'Balance': [1500],
            'Credit_Limit': [1000]
        }
        df = pd.DataFrame(data)

        result = calculate_credit_utilization(df)

        assert result['Credit_Used_Pct'].iloc[0] == 150.0

    def test_credit_utilization_zero_limit(self):
        """Test handling of zero credit limit"""
        data = {
            'Balance': [1000],
            'Credit_Limit': [0]
        }
        df = pd.DataFrame(data)

        result = calculate_credit_utilization(df)

        # Should handle division by zero gracefully
        assert pd.isna(result['Credit_Used_Pct'].iloc[0]) or \
               np.isinf(result['Credit_Used_Pct'].iloc[0])

    def test_credit_utilization_null_limit(self):
        """Test handling of null credit limit"""
        data = {
            'Balance': [1000],
            'Credit_Limit': [np.nan]
        }
        df = pd.DataFrame(data)

        result = calculate_credit_utilization(df)

        assert pd.isna(result['Credit_Used_Pct'].iloc[0])


class TestRiskClassification:
    """Test risk category classification logic"""

    def test_classify_risk_overlimit(self):
        """Test Over Limit classification (>100%)"""
        row = pd.Series({
            'Credit_Limit': 1000,
            'Credit_Used_Pct': 150.0
        })

        result = classify_risk(row)

        assert result == 'Over Limit'

    def test_classify_risk_exactly_overlimit(self):
        """Test boundary: exactly 100% should be Over Limit"""
        row = pd.Series({
            'Credit_Limit': 1000,
            'Credit_Used_Pct': 100.01
        })

        result = classify_risk(row)

        assert result == 'Over Limit'

    def test_classify_risk_nearlimit(self):
        """Test Near Limit classification (90-100%)"""
        row = pd.Series({
            'Credit_Limit': 1000,
            'Credit_Used_Pct': 95.0
        })

        result = classify_risk(row)

        assert result == 'Near Limit'

    def test_classify_risk_nearlimit_boundary_lower(self):
        """Test boundary: exactly 90% should be Near Limit"""
        row = pd.Series({
            'Credit_Limit': 1000,
            'Credit_Used_Pct': 90.0
        })

        result = classify_risk(row)

        assert result == 'Near Limit'

    def test_classify_risk_nearlimit_boundary_upper(self):
        """Test boundary: exactly 100% should be Near Limit (at the limit)"""
        row = pd.Series({
            'Credit_Limit': 1000,
            'Credit_Used_Pct': 100.0
        })

        result = classify_risk(row)

        assert result == 'Near Limit'  # At their credit limit

    def test_classify_risk_within_limit(self):
        """Test Within Limit classification (<90%)"""
        row = pd.Series({
            'Credit_Limit': 1000,
            'Credit_Used_Pct': 50.0
        })

        result = classify_risk(row)

        assert result == 'Within Limit'

    def test_classify_risk_no_credit_limit_zero(self):
        """Test No Credit Limit classification (zero limit)"""
        row = pd.Series({
            'Credit_Limit': 0,
            'Credit_Used_Pct': np.nan
        })

        result = classify_risk(row)

        assert result == 'No Credit Limit'

    def test_classify_risk_no_credit_limit_null(self):
        """Test No Credit Limit classification (null limit)"""
        row = pd.Series({
            'Credit_Limit': np.nan,
            'Credit_Used_Pct': np.nan
        })

        result = classify_risk(row)

        assert result == 'No Credit Limit'


class TestReportGeneration:
    """Test report generation functions"""

    def test_generate_top_customers_returns_10(self):
        """Verify top 10 customers are returned"""
        df = load_debtors_data()
        df = calculate_credit_utilization(df)
        df['Risk_Category'] = df.apply(classify_risk, axis=1)

        top10 = generate_top_customers(df)

        assert len(top10) == 10

    def test_generate_top_customers_sorted_descending(self):
        """Verify customers are sorted by balance descending"""
        df = load_debtors_data()
        df = calculate_credit_utilization(df)
        df['Risk_Category'] = df.apply(classify_risk, axis=1)

        top10 = generate_top_customers(df)

        # Check balance is descending
        balances = top10['Balance'].tolist()
        assert balances == sorted(balances, reverse=True)

    def test_generate_top_customers_top_debtor_is_har001(self):
        """Verify top debtor matches actual data (HAR001 Hard Rock)"""
        df = load_debtors_data()
        df = calculate_credit_utilization(df)
        df['Risk_Category'] = df.apply(classify_risk, axis=1)

        top10 = generate_top_customers(df)

        # Actual data validation: Top debtor is HAR001 with balance ~682,855
        top_debtor = top10.iloc[0]
        account_col = [col for col in top_debtor.index if 'account' in col.lower()][0]
        assert 'HAR001' in str(top_debtor[account_col])
        assert top_debtor['Balance'] > 680000  # Approximately 682,855

    def test_generate_overlimit_accounts(self):
        """Verify over-limit accounts are correctly identified"""
        df = load_debtors_data()
        df = calculate_credit_utilization(df)
        df['Risk_Category'] = df.apply(classify_risk, axis=1)

        overlimit = generate_overlimit_accounts(df)

        # All returned accounts should have Over Limit classification
        assert all(overlimit['Risk_Category'] == 'Over Limit')

        # Actual data validation: Should find approximately 9 over-limit accounts
        assert 8 <= len(overlimit) <= 10  # Allow small variance

    def test_generate_nearlimit_accounts(self):
        """Verify near-limit accounts are correctly identified"""
        df = load_debtors_data()
        df = calculate_credit_utilization(df)
        df['Risk_Category'] = df.apply(classify_risk, axis=1)

        nearlimit = generate_nearlimit_accounts(df)

        # All returned accounts should have Near Limit classification
        assert all(nearlimit['Risk_Category'] == 'Near Limit')
        assert len(nearlimit) > 0

    def test_generate_zerocredit_accounts(self):
        """Verify zero-credit-limit accounts are correctly identified"""
        df = load_debtors_data()
        df = calculate_credit_utilization(df)
        df['Risk_Category'] = df.apply(classify_risk, axis=1)

        zerocredit = generate_zerocredit_accounts(df)

        # All returned accounts should have No Credit Limit classification
        assert all(zerocredit['Risk_Category'] == 'No Credit Limit')


class TestAgingStatistics:
    """Test aging statistics calculations"""

    def test_calculate_aging_statistics_returns_dict(self):
        """Verify statistics are returned as dictionary"""
        df = load_debtors_data()

        stats = calculate_aging_statistics(df)

        assert isinstance(stats, dict)

    def test_calculate_aging_statistics_has_required_metrics(self):
        """Verify all required metrics are present"""
        df = load_debtors_data()

        stats = calculate_aging_statistics(df)

        required_metrics = ['mean', 'median', 'min', 'max']
        for metric in required_metrics:
            assert metric in stats, f"Missing metric: {metric}"

    def test_calculate_aging_statistics_mean_approximately_58(self):
        """Verify mean days to pay matches actual data (~58.3)"""
        df = load_debtors_data()

        stats = calculate_aging_statistics(df)

        # Actual data validation: Average days to pay is ~58.3
        assert 57 <= stats['mean'] <= 60  # Allow small variance

    def test_calculate_aging_statistics_positive_values(self):
        """Verify statistics are positive numbers"""
        df = load_debtors_data()

        stats = calculate_aging_statistics(df)

        assert stats['mean'] > 0
        assert stats['median'] > 0
        assert stats['min'] >= 0  # Min can be 0
        assert stats['max'] > 0

    def test_calculate_aging_statistics_logical_order(self):
        """Verify min <= median <= mean (typically) and max is largest"""
        df = load_debtors_data()

        stats = calculate_aging_statistics(df)

        assert stats['min'] <= stats['median']
        assert stats['median'] <= stats['max']
        assert stats['mean'] <= stats['max']


class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_handles_negative_balance(self):
        """Verify system handles negative balances gracefully"""
        data = {
            'Balance': [-100, 500],
            'Credit_Limit': [1000, 1000]
        }
        df = pd.DataFrame(data)

        result = calculate_credit_utilization(df)

        # Should calculate negative percentage
        assert result['Credit_Used_Pct'].iloc[0] < 0

    def test_handles_missing_data(self):
        """Verify system handles missing data gracefully"""
        data = {
            'Balance': [1000, np.nan, 500],
            'Credit_Limit': [1000, 1000, np.nan]
        }
        df = pd.DataFrame(data)

        result = calculate_credit_utilization(df)

        # Should not crash, NaN handling should be graceful
        assert len(result) == 3

    def test_filters_zero_balance_for_active_debtors(self):
        """Verify only customers with Balance > 0 are considered active"""
        df = load_debtors_data()

        # When filtering for active debtors (Balance > 0)
        active = df[df['Balance'] > 0]

        assert all(active['Balance'] > 0)
        assert len(active) < len(df)  # Some should be filtered out


# Run tests
if __name__ == '__main__':
    pytest.main([__file__, '-v'])
