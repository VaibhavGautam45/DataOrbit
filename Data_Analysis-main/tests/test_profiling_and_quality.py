"""Tests for deterministic dataset profiling and data quality assessment."""

from __future__ import annotations

import pandas as pd

from core.data_quality import assess_data_quality
from core.profiling import column_profiles_to_dataframe, profile_dataset


def test_profiling_metrics_and_outliers() -> None:
    df = pd.DataFrame(
        {
            "order_id": [1, 2, 3, 4, 5, 6, 7],
            "category": ["A", "A", "B", "B", "B", "C", None],
            "revenue": [10.0, 12.0, 11.0, 13.0, 12.5, 11.5, 500.0],
            "is_active": [True, False, True, True, False, True, True],
            "const": ["same"] * 7,
        }
    )
    df_with_dup = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    prof = profile_dataset(df_with_dup)

    assert prof.total_rows == 8
    assert prof.total_columns == 5
    assert prof.duplicate_rows == 1
    assert prof.missing_cells == 1
    assert "const" in prof.constant_columns
    assert "revenue" in prof.numeric_columns
    assert "category" in prof.categorical_columns
    assert "is_active" in prof.boolean_columns

    rev_prof = next(p for p in prof.column_profiles if p.name == "revenue")
    assert rev_prof.outlier_count >= 1
    assert rev_prof.median == 11.75

    tbl = column_profiles_to_dataframe(prof)
    assert len(tbl) == 5


def test_data_quality_non_mutating_and_issues(messy_df: pd.DataFrame) -> None:
    snapshot = messy_df.copy(deep=True)
    qual = assess_data_quality(messy_df)

    # Must NEVER mutate input DataFrame
    pd.testing.assert_frame_equal(messy_df, snapshot)

    assert 0.0 <= qual.quality_score <= 100.0
    assert qual.confirmed_issues
    assert qual.potential_issues
    assert qual.recommendations

    confirmed_ids = {i.issue_id for i in qual.confirmed_issues}
    potential_ids = {i.issue_id for i in qual.potential_issues}

    assert "duplicate_rows" in confirmed_ids
    assert "missing_values" in confirmed_ids
    assert "constant_columns" in confirmed_ids
    assert "leading_trailing_whitespace" in confirmed_ids
    assert "inconsistent_types" in confirmed_ids
    assert "invalid_dates" in confirmed_ids

    assert "suspicious_placeholders" in potential_ids
    assert "negative_metrics" in potential_ids
    assert "statistical_outliers" in potential_ids
