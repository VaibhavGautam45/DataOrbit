"""Tests for the zero-eval Schema-Constrained Query Engine."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from core.query_engine import (
    FilterCondition,
    StructuredQuerySpec,
    augment_numeric_like_columns,
    detect_verified_total_categories,
    execute_structured_query,
    run_secure_query,
)


def test_query_aggregations_ranking_timeseries_correlation(sample_sales_df: pd.DataFrame) -> None:
    # 1. Ranking / groupby
    spec_rank = StructuredQuerySpec(
        operation_type="ranking",
        groupby_columns=["Product"],
        metric_column="Revenue",
        aggregation="sum",
        sort_ascending=False,
        limit=5,
    )
    res, tbl, method, cols, _ = execute_structured_query(sample_sales_df, spec_rank)
    assert tbl.iloc[0]["Product"] == "Laptop"
    assert tbl.iloc[0]["sum_Revenue"] == 4800.0
    assert "Product" in cols and "Revenue" in cols

    # 2. Filtered aggregate
    spec_agg = StructuredQuerySpec(
        operation_type="aggregate",
        filters=[FilterCondition(column="City", operator="eq", value="north")],
        metric_column="Revenue",
        aggregation="sum",
    )
    val, _, _, _, _ = execute_structured_query(sample_sales_df, spec_agg)
    assert val == 6000.0

    # 3. Time-series monthly growth
    spec_ts = StructuredQuerySpec(
        operation_type="time_series",
        date_column="Date",
        metric_column="Revenue",
        time_granularity="month",
        aggregation="sum",
        include_period_growth=True,
    )
    _, ts_tbl, _, _, _ = execute_structured_query(sample_sales_df, spec_ts)
    assert list(ts_tbl["period"]) == ["2024-01", "2024-02", "2024-03"]
    assert list(ts_tbl["sum_Revenue"]) == [1500.0, 2620.0, 3600.0]
    assert "growth_pct" in ts_tbl.columns

    # 4. Correlation
    spec_corr = StructuredQuerySpec(
        operation_type="correlation",
        metric_column="Quantity",
        secondary_metric_column="Revenue",
    )
    r_val, _, _, _, _ = execute_structured_query(sample_sales_df, spec_corr)
    assert -1.0 <= r_val <= 1.0

    # 5. Missing values
    spec_miss = StructuredQuerySpec(operation_type="missing_values")
    _, m_tbl, _, _, _ = execute_structured_query(sample_sales_df, spec_miss)
    assert m_tbl["missing_count"].sum() == 0


def test_query_validation_rejects_invalid_columns(sample_sales_df: pd.DataFrame) -> None:
    bad_spec = StructuredQuerySpec(
        operation_type="aggregate",
        metric_column="nonexistent_col",
        aggregation="sum",
    )
    with pytest.raises(ValueError, match="Unknown metric column"):
        execute_structured_query(sample_sales_df, bad_spec)

    bad_filter = StructuredQuerySpec(
        operation_type="filter_records",
        filters=[FilterCondition(column="__import__('os')", operator="eq", value="x")],
    )
    with pytest.raises(ValueError, match="Unknown filter column"):
        execute_structured_query(sample_sales_df, bad_filter)


def test_numeric_companion_and_verified_totals() -> None:
    df = pd.DataFrame(
        {
            "year": [2022, 2022, 2022, 2023, 2023, 2023, 2024, 2024, 2024, 2025, 2025, 2025],
            "band": [
                "small", "large", "Total_All",
                "small", "large", "Total_All",
                "small", "large", "Total_All",
                "small", "large", "Total_All",
            ],
            "value": ["10", "20", "30", "15", "25", "40", "20", "30", "50", "25", "C", "60"],
        }
    )
    aug = augment_numeric_like_columns(df)
    assert "value_numeric" in aug.columns
    totals = detect_verified_total_categories(aug)
    assert "band" in totals
    assert "Total_All" in totals["band"]


def test_run_secure_query_mocked_llm_and_empty_result(sample_sales_df: pd.DataFrame) -> None:
    spec = StructuredQuerySpec(
        operation_type="ranking",
        groupby_columns=["City"],
        metric_column="Revenue",
        aggregation="sum",
        limit=1,
    )
    with (
        patch("core.query_engine.plan_structured_query", return_value=spec),
        patch("core.query_engine.phrase_query_answer", return_value="North has the highest revenue at $6,000."),
    ):
        res = run_secure_query(
            "Which city has the highest sales?",
            sample_sales_df,
            llm_deterministic=MagicMock(),
        )
        assert res.success is True
        assert "North" in res.answer
        assert res.result_table is not None

    empty_spec = StructuredQuerySpec(
        operation_type="filter_records",
        filters=[FilterCondition(column="City", operator="eq", value="Atlantis")],
    )
    with patch("core.query_engine.plan_structured_query", return_value=empty_spec):
        res_empty = run_secure_query(
            "Show sales in Atlantis",
            sample_sales_df,
            llm_deterministic=MagicMock(),
        )
        assert res_empty.success is True
        assert "no matching" in res_empty.answer.lower()
