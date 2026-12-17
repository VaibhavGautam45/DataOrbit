"""Tests for all 10 supported chart types, validation, and recommendations."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from core.visualization import (
    SUPPORTED_CHART_TYPES,
    ChartSpec,
    recommend_charts,
    render_chart,
)


def test_all_10_chart_types_render(sample_sales_df: pd.DataFrame, tmp_path: Path) -> None:
    df = sample_sales_df.copy()
    # Add missing value to verify graceful missing-value handling
    df.loc[len(df)] = ["2024-03-25", "Mouse", "Electronics", None, 4, 25.0, 100.0]

    specs = [
        ChartSpec("bar", x_col="Product", y_col="Revenue"),
        ChartSpec("horizontal_bar", x_col="City", y_col="Revenue"),
        ChartSpec("line", x_col="Date", y_col="Revenue"),
        ChartSpec("area", x_col="Date", y_col="Revenue"),
        ChartSpec("histogram", x_col="Revenue"),
        ChartSpec("pie", x_col="Category"),
        ChartSpec("scatter", x_col="UnitPrice", y_col="Revenue"),
        ChartSpec("box", x_col="Category", y_col="Revenue"),
        ChartSpec("heatmap", x_col="Product", color_col="City", y_col="Revenue"),
        ChartSpec("correlation_matrix"),
    ]
    assert {s.chart_type for s in specs} == set(SUPPORTED_CHART_TYPES)

    for s in specs:
        art = render_chart(df, s, str(tmp_path))
        out_path = Path(art.path)
        assert out_path.exists()
        assert out_path.stat().st_size > 1000


def test_chart_invalid_inputs_and_auto_recommend(sample_sales_df: pd.DataFrame, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        render_chart(sample_sales_df, ChartSpec("bar", x_col="missing_col"), str(tmp_path))

    with pytest.raises(ValueError):
        render_chart(sample_sales_df, ChartSpec("unknown_chart"), str(tmp_path))

    recs = recommend_charts(sample_sales_df)
    assert len(recs) >= 2

