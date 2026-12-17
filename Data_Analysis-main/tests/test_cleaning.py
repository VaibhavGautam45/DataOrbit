"""Tests for non-destructive Data Cleaning Workspace."""

from __future__ import annotations

import pandas as pd
import pytest

from core.cleaning import CleaningManager


def test_cleaning_operations_undo_and_reset(messy_df: pd.DataFrame) -> None:
    mgr = CleaningManager(messy_df)
    assert mgr.original_df.shape == messy_df.shape

    # Preview without modifying
    prev = mgr.preview("remove_duplicates", {"keep": "first"})
    assert prev.rows_before == 6
    assert prev.rows_after == 5
    assert prev.is_destructive is True
    assert mgr.current_df.shape[0] == 6

    # Destructive op requires confirmation
    with pytest.raises(ValueError, match="confirmation"):
        mgr.apply("remove_duplicates", {"keep": "first"}, confirmed=False)

    # Confirmed apply
    rec1 = mgr.apply("remove_duplicates", {"keep": "first"}, confirmed=True)
    assert rec1.rows_after == 5
    assert mgr.current_df.shape[0] == 5

    # Trim whitespace & normalize text
    mgr.apply("trim_whitespace", {"columns": ["name"]})
    assert mgr.current_df.loc[0, "name"] == "Alice"

    mgr.apply("normalize_text", {"columns": ["name"], "mode": "upper"})
    assert mgr.current_df.loc[0, "name"] == "ALICE"

    # Fill missing value with custom
    mgr.apply("fill_missing", {"columns": ["name"], "strategy": "custom", "custom_value": "UNKNOWN"})
    assert mgr.current_df["name"].isna().sum() == 0

    # Convert dtype numeric
    mgr.apply("convert_dtype", {"column": "amount", "target_type": "numeric"})
    assert pd.api.types.is_numeric_dtype(mgr.current_df["amount"])

    # Fill numeric missing with median
    mgr.apply("fill_missing", {"columns": ["amount"], "strategy": "median"})
    assert mgr.current_df["amount"].isna().sum() == 0

    # Rename & remove columns
    mgr.apply("rename_column", {"old_name": "constant_col", "new_name": "const_renamed"})
    assert "const_renamed" in mgr.current_df.columns
    mgr.apply("remove_columns", {"columns": ["const_renamed"]}, confirmed=True)
    assert "const_renamed" not in mgr.current_df.columns

    # Filter rows
    mgr.apply("filter_rows", {"column": "price", "operator": ">", "value": "0"}, confirmed=True)
    assert (mgr.current_df["price"] > 0).all()

    # Undo last step
    assert mgr.can_undo()
    assert mgr.undo() is True
    assert (mgr.current_df["price"] <= 0).any()

    # Reset restores untouched original_df
    mgr.reset()
    pd.testing.assert_frame_equal(mgr.current_df, messy_df)
    assert len(mgr.history) == 0
    assert not mgr.can_undo()

