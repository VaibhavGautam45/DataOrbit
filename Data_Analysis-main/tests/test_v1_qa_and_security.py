"""v1.0 QA, AI Provider Health, Security Regression, and Theme-Adaptive Tests."""

from __future__ import annotations

import io
import os
import time
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from agent import agents
from core.ingestion import load_dataset
from core.query_engine import FilterCondition, StructuredQuerySpec, execute_structured_query
from core.reporting import build_report_payload, generate_markdown_report, generate_pdf_report
from core.visualization import ChartSpec, render_chart
from ui.state import prune_stale_temp_dirs
from ui.theme import DARK_TOKENS, LIGHT_TOKENS, build_theme_css


def test_corrupted_xlsx_and_zip_bomb_rejected() -> None:
    # Corrupted bytes pretending to be xlsx
    with pytest.raises(ValueError, match="not a valid ZIP"):
        load_dataset(b"not a zip at all", filename="corrupted.xlsx")

    # Valid ZIP but huge declared uncompressed size -> mocked infolist check
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("xl/workbook.xml", "<workbook/>")
    raw_zip = buf.getvalue()

    fake_info = MagicMock()
    fake_info.file_size = 300 * 1024 * 1024  # 300 MB > 250 MB limit
    with patch("core.ingestion.zipfile.ZipFile") as mock_zf:
        mock_zf.return_value.__enter__.return_value.infolist.return_value = [fake_info]
        with pytest.raises(ValueError, match="exceeds safety limit"):
            load_dataset(raw_zip, filename="bomb.xlsx")


def test_query_engine_division_by_zero_nulls_and_type_mismatch() -> None:
    df = pd.DataFrame(
        {
            "Date": ["2024-01-01", "2024-02-01", "2024-03-01"],
            "Category": ["A", None, "A"],
            "Revenue": [0.0, 100.0, 0.0],
        }
    )
    # Time series with 0.0 baseline -> growth_pct should be NaN/None, never crash
    ts_spec = StructuredQuerySpec(
        operation_type="time_series",
        date_column="Date",
        metric_column="Revenue",
        time_granularity="month",
        aggregation="sum",
        include_period_growth=True,
    )
    _, ts_tbl, _, _, _ = execute_structured_query(df, ts_spec)
    assert len(ts_tbl) == 3

    # Compare with total == 0 -> no ZeroDivisionError
    cmp_df = pd.DataFrame({"Category": ["A", "B"], "Revenue": [0.0, 0.0]})
    cmp_spec = StructuredQuerySpec(
        operation_type="compare",
        groupby_columns=["Category"],
        metric_column="Revenue",
        aggregation="sum",
    )
    _, cmp_tbl, _, _, _ = execute_structured_query(cmp_df, cmp_spec)
    assert len(cmp_tbl) == 2

    # Type mismatch on numeric gt filter with non-numeric string -> clean ValueError
    bad_type = StructuredQuerySpec(
        operation_type="filter_records",
        filters=[FilterCondition(column="Revenue", operator="gt", value="not_a_number")],
    )
    with pytest.raises(ValueError, match="Numeric filter value required"):
        execute_structured_query(df, bad_type)


def test_provider_health_states() -> None:
    with patch("agent.agents.is_api_key_configured", return_value=False):
        h = agents.check_provider_health(ping_live=True)
        assert h.configured is False
        assert h.reachable is False
        assert "Offline" in h.status_label

    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(content="OK")
    with (
        patch("agent.agents.is_api_key_configured", return_value=True),
        patch("agent.agents.get_llm", return_value=mock_llm),
    ):
        h_ok = agents.check_provider_health(ping_live=True)
        assert h_ok.configured is True
        assert h_ok.reachable is True
        assert "Healthy" in h_ok.status_label

    mock_empty = MagicMock()
    mock_empty.invoke.return_value = MagicMock(content="   ")
    with (
        patch("agent.agents.is_api_key_configured", return_value=True),
        patch("agent.agents.get_llm", return_value=mock_empty),
    ):
        h_empty = agents.check_provider_health(ping_live=True)
        assert h_empty.reachable is False
        assert "Empty" in h_empty.status_label

    with (
        patch("agent.agents.is_api_key_configured", return_value=True),
        patch("agent.agents.get_llm", side_effect=TimeoutError("network timeout")),
    ):
        h_err = agents.check_provider_health(ping_live=True)
        assert h_err.reachable is False
        assert "Unreachable" in h_err.status_label


def test_theme_tokens_css_and_adaptive_charts(sample_sales_df: pd.DataFrame, tmp_path: Path) -> None:
    light_css = build_theme_css("light")
    dark_css = build_theme_css("dark")
    assert LIGHT_TOKENS["bg"] in light_css
    assert DARK_TOKENS["bg"] in dark_css
    assert "prefers-reduced-motion: reduce" in light_css
    assert "doOrbMorph" in light_css

    for mode in ("light", "dark"):
        art = render_chart(
            sample_sales_df,
            ChartSpec("bar", x_col="Product", y_col="Revenue", theme=mode),
            str(tmp_path),
        )
        assert Path(art.path).exists()

    # All-NaN column rejected cleanly
    nan_df = pd.DataFrame({"x": [None, None], "y": [1, 2]})
    with pytest.raises(ValueError):
        render_chart(nan_df, ChartSpec("histogram", x_col="x"), str(tmp_path))


def test_reports_handle_special_characters_and_temp_cleanup(sample_sales_df: pd.DataFrame, tmp_path: Path) -> None:
    payload = build_report_payload(
        question="Check <Q1> & Q2 revenue (100% €/$)?",
        dataset_name="sales & <test>.csv",
        executive_summary="Revenue > $1,000 & < 10% returns.",
        statistics={"row_count": 6, "column_count": 7, "missing_values": {}},
        charts=[],
        insights_text="- **A & B**: <10% variance",
    )
    md = generate_markdown_report(payload)
    assert "sales & <test>.csv" in md
    pdf = generate_pdf_report(payload)
    assert pdf.startswith(b"%PDF")

    # Stale temp dir pruning
    stale_dir = Path(os.path.join(os.environ.get("TEMP", str(tmp_path)), "dataorbit_charts_test_stale"))
    stale_dir.mkdir(parents=True, exist_ok=True)
    old_time = time.time() - 30000
    os.utime(stale_dir, (old_time, old_time))
    removed = prune_stale_temp_dirs(max_age_seconds=3600)
    assert removed >= 1
    assert not stale_dir.exists()

