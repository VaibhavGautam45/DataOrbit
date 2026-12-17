"""
core/cleaning.py
----------------
Non-destructive interactive Data Cleaning engine.
Supports preview-before-apply, before/after comparisons, undo, reset to original,
and full operation history. Never mutates the original DataFrame.
"""

from __future__ import annotations

import warnings as py_warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from core.logging_utils import log_event
from core.validation import is_string_dtype, validate_columns_exist

DESTRUCTIVE_OPERATIONS = {
    "remove_duplicates",
    "remove_columns",
    "filter_rows",
    "remove_invalid_records",
    "drop_missing_rows",
}


@dataclass
class CleaningOperationRecord:
    """Audit record for an applied cleaning step."""

    step: int
    timestamp: str
    operation: str
    summary: str
    params: Dict[str, Any]
    rows_before: int
    rows_after: int
    cols_before: int
    cols_after: int
    is_destructive: bool


@dataclass
class CleaningPreview:
    """Before/after preview of a cleaning operation before committing."""

    operation: str
    summary: str
    is_destructive: bool
    rows_before: int
    rows_after: int
    cols_before: int
    cols_after: int
    missing_before: int
    missing_after: int
    resulting_df: pd.DataFrame
    warnings: List[str] = field(default_factory=list)


def _apply_raw_operation(
    df: pd.DataFrame,
    operation: str,
    params: Dict[str, Any],
) -> Tuple[pd.DataFrame, str, bool, List[str]]:
    """
    Pure function applying a single cleaning operation on a copy of `df`.
    Returns (new_df, human_summary, is_destructive, warnings).
    """
    out = df.copy()
    warnings: List[str] = []

    if operation == "remove_duplicates":
        subset = params.get("subset") or None
        if subset:
            validate_columns_exist(subset, out)
        keep = params.get("keep", "first")
        before = len(out)
        out = out.drop_duplicates(subset=subset, keep=keep).reset_index(drop=True)
        removed = before - len(out)
        scope = f"on columns {', '.join(subset)}" if subset else "across all columns"
        return out, f"Removed {removed:,} duplicate row(s) {scope} (keep='{keep}').", True, warnings

    if operation == "fill_missing":
        columns = params.get("columns") or []
        strategy = params.get("strategy", "mean")
        custom_value = params.get("custom_value")
        validate_columns_exist(columns, out)
        if not columns:
            raise ValueError("Select at least one column for missing-value handling.")

        if strategy == "drop_rows":
            before = len(out)
            out = out.dropna(subset=columns).reset_index(drop=True)
            removed = before - len(out)
            return out, f"Dropped {removed:,} row(s) with missing values in {', '.join(columns)}.", True, warnings

        filled_total = 0
        for col in columns:
            na_mask = out[col].isna()
            na_count = int(na_mask.sum())
            if na_count == 0:
                continue

            if strategy == "mean":
                if not pd.api.types.is_numeric_dtype(out[col]):
                    raise ValueError(f"Mean fill requires a numeric column ('{col}' is {out[col].dtype}).")
                fill_val = float(out[col].mean())
                out[col] = out[col].fillna(fill_val)
            elif strategy == "median":
                if not pd.api.types.is_numeric_dtype(out[col]):
                    raise ValueError(f"Median fill requires a numeric column ('{col}' is {out[col].dtype}).")
                fill_val = float(out[col].median())
                out[col] = out[col].fillna(fill_val)
            elif strategy == "mode":
                modes = out[col].dropna().mode()
                if modes.empty:
                    warnings.append(f"Column '{col}' has no non-null mode; skipped.")
                    continue
                out[col] = out[col].fillna(modes.iloc[0])
            elif strategy == "ffill":
                out[col] = out[col].ffill()
            elif strategy == "bfill":
                out[col] = out[col].bfill()
            elif strategy == "custom":
                if custom_value is None or str(custom_value) == "":
                    raise ValueError("Provide a custom replacement value.")
                val: Any = custom_value
                if pd.api.types.is_numeric_dtype(out[col]):
                    try:
                        val = float(custom_value)
                    except ValueError as exc:
                        raise ValueError(
                            f"Custom value '{custom_value}' cannot be placed into numeric column '{col}'."
                        ) from exc
                out[col] = out[col].fillna(val)
            else:
                raise ValueError(f"Unsupported missing-value strategy: {strategy}")

            filled_total += na_count - int(out[col].isna().sum())

        return (
            out,
            f"Filled {filled_total:,} missing cell(s) in {', '.join(columns)} using '{strategy}'.",
            False,
            warnings,
        )

    if operation == "rename_column":
        old_name = params.get("old_name", "")
        new_name = str(params.get("new_name", "")).strip()
        validate_columns_exist([old_name], out)
        if not new_name:
            raise ValueError("New column name cannot be empty.")
        if new_name in out.columns and new_name != old_name:
            raise ValueError(f"Column '{new_name}' already exists.")
        out = out.rename(columns={old_name: new_name})
        return out, f"Renamed column '{old_name}' to '{new_name}'.", False, warnings

    if operation == "remove_columns":
        columns = params.get("columns") or []
        validate_columns_exist(columns, out)
        if not columns:
            raise ValueError("Select at least one column to remove.")
        if len(columns) >= len(out.columns):
            raise ValueError("Cannot remove every column from the dataset.")
        out = out.drop(columns=columns)
        return out, f"Removed {len(columns)} column(s): {', '.join(columns)}.", True, warnings

    if operation == "convert_dtype":
        col = params.get("column", "")
        target = params.get("target_type", "")
        validate_columns_exist([col], out)
        if target == "numeric":
            before_na = int(out[col].isna().sum())
            out[col] = pd.to_numeric(out[col], errors="coerce")
            coerced = int(out[col].isna().sum()) - before_na
            if coerced > 0:
                warnings.append(f"{coerced:,} non-numeric value(s) in '{col}' became NaN.")
        elif target == "integer":
            before_na = int(out[col].isna().sum())
            num = pd.to_numeric(out[col], errors="coerce")
            coerced = int(num.isna().sum()) - before_na
            if coerced > 0:
                warnings.append(f"{coerced:,} non-numeric value(s) in '{col}' became <NA>.")
            out[col] = num.round(0).astype("Int64")
        elif target == "string":
            out[col] = out[col].astype("string")
        elif target == "datetime":
            before_na = int(out[col].isna().sum())
            with py_warnings.catch_warnings():
                py_warnings.simplefilter("ignore", UserWarning)
                out[col] = pd.to_datetime(out[col], errors="coerce", format="mixed")
            coerced = int(out[col].isna().sum()) - before_na
            if coerced > 0:
                warnings.append(f"{coerced:,} invalid date value(s) in '{col}' became NaT.")
        elif target == "boolean":
            truthy = {"true", "1", "yes", "y", "t"}
            falsy = {"false", "0", "no", "n", "f"}

            def _to_bool(v: Any) -> Any:
                if pd.isna(v):
                    return pd.NA
                s = str(v).strip().lower()
                if s in truthy:
                    return True
                if s in falsy:
                    return False
                return pd.NA

            out[col] = out[col].map(_to_bool).astype("boolean")
        elif target == "category":
            out[col] = out[col].astype("category")
        else:
            raise ValueError(f"Unsupported target data type: {target}")

        return out, f"Converted column '{col}' to {target}.", False, warnings

    if operation == "trim_whitespace":
        columns = params.get("columns") or [c for c in out.columns if is_string_dtype(out[c])]
        validate_columns_exist(columns, out)
        changed_cols: List[str] = []
        for col in columns:
            if is_string_dtype(out[col]):
                non_null = out[col].notna()
                out.loc[non_null, col] = out.loc[non_null, col].astype(str).str.strip()
                changed_cols.append(col)
        if not changed_cols:
            raise ValueError("No text columns selected to trim.")
        return out, f"Trimmed leading/trailing whitespace in {', '.join(changed_cols)}.", False, warnings

    if operation == "normalize_text":
        columns = params.get("columns") or []
        mode = params.get("mode", "lower")
        validate_columns_exist(columns, out)
        if not columns:
            raise ValueError("Select at least one text column to normalize.")
        for col in columns:
            if not is_string_dtype(out[col]):
                raise ValueError(f"Column '{col}' is not a text column.")
            mask = out[col].notna()
            s = out.loc[mask, col].astype(str)
            if mode == "lower":
                s = s.str.lower()
            elif mode == "upper":
                s = s.str.upper()
            elif mode == "title":
                s = s.str.title()
            elif mode == "collapse_spaces":
                s = s.str.replace(r"\s+", " ", regex=True).str.strip()
            else:
                raise ValueError(f"Unsupported text normalization mode: {mode}")
            out.loc[mask, col] = s
        return out, f"Normalized text ({mode}) in {', '.join(columns)}.", False, warnings

    if operation == "filter_rows":
        col = params.get("column", "")
        op = params.get("operator", "==")
        val = params.get("value", "")
        validate_columns_exist([col], out)
        before = len(out)
        s = out[col]

        if op == "is_null":
            mask = s.isna()
        elif op == "not_null":
            mask = s.notna()
        elif op in ("contains", "not_contains"):
            pattern = str(val)
            contains = s.astype(str).str.lower().str.contains(pattern.lower(), na=False, regex=False)
            mask = contains if op == "contains" else ~contains
        elif op in ("==", "!=", ">", ">=", "<", "<="):
            if pd.api.types.is_numeric_dtype(s.dtype):
                try:
                    cmp_val: Any = float(val)
                except ValueError as exc:
                    raise ValueError(f"Numeric column '{col}' requires a numeric comparison value.") from exc
                series_cmp = s
            elif pd.api.types.is_datetime64_any_dtype(s.dtype):
                cmp_val = pd.to_datetime(val, errors="raise")
                series_cmp = s
            else:
                cmp_val = str(val)
                series_cmp = s.astype(str)

            if op == "==":
                mask = series_cmp == cmp_val
            elif op == "!=":
                mask = series_cmp != cmp_val
            elif op == ">":
                mask = series_cmp > cmp_val
            elif op == ">=":
                mask = series_cmp >= cmp_val
            elif op == "<":
                mask = series_cmp < cmp_val
            else:
                mask = series_cmp <= cmp_val
        else:
            raise ValueError(f"Unsupported filter operator: {op}")

        out = out.loc[mask].reset_index(drop=True)
        removed = before - len(out)
        return (
            out,
            f"Filtered rows where '{col}' {op} '{val}' (kept {len(out):,}, removed {removed:,}).",
            True,
            warnings,
        )

    if operation == "remove_invalid_records":
        rule = params.get("rule", "non_numeric_in_column")
        col = params.get("column")
        before = len(out)

        if rule == "non_numeric_in_column":
            if not col:
                raise ValueError("Select a column to validate.")
            validate_columns_exist([col], out)
            parsed = pd.to_numeric(out[col], errors="coerce")
            out = out.loc[parsed.notna()].reset_index(drop=True)
            desc = f"invalid/non-numeric entries in '{col}'"
        elif rule == "invalid_dates_in_column":
            if not col:
                raise ValueError("Select a date column to validate.")
            validate_columns_exist([col], out)
            with py_warnings.catch_warnings():
                py_warnings.simplefilter("ignore", UserWarning)
                parsed = pd.to_datetime(out[col], errors="coerce", format="mixed")
            out = out.loc[parsed.notna()].reset_index(drop=True)
            desc = f"invalid dates in '{col}'"
        elif rule == "sparse_rows":
            min_non_null_frac = float(params.get("min_non_null_fraction", 0.5))
            keep_mask = out.notna().mean(axis=1) >= min_non_null_frac
            out = out.loc[keep_mask].reset_index(drop=True)
            desc = f"sparse rows with <{int(min_non_null_frac * 100)}% populated fields"
        else:
            raise ValueError(f"Unsupported invalid-record rule: {rule}")

        removed = before - len(out)
        return out, f"Removed {removed:,} row(s) matching {desc}.", True, warnings

    raise ValueError(f"Unknown cleaning operation: {operation}")


def preview_cleaning_operation(
    df: pd.DataFrame,
    operation: str,
    params: Dict[str, Any],
) -> CleaningPreview:
    """Compute a non-destructive preview of a cleaning operation before applying it."""
    new_df, summary, is_destructive, warnings = _apply_raw_operation(df, operation, params)
    return CleaningPreview(
        operation=operation,
        summary=summary,
        is_destructive=is_destructive,
        rows_before=int(df.shape[0]),
        rows_after=int(new_df.shape[0]),
        cols_before=int(df.shape[1]),
        cols_after=int(new_df.shape[1]),
        missing_before=int(df.isna().sum().sum()),
        missing_after=int(new_df.isna().sum().sum()),
        resulting_df=new_df,
        warnings=warnings,
    )


class CleaningManager:
    """
    Stateful non-destructive cleaning manager that preserves the original dataset,
    supports undo/reset, and logs every transformation.
    """

    def __init__(self, original_df: pd.DataFrame, max_undo: int = 25) -> None:
        self.original_df: pd.DataFrame = original_df.copy()
        self.current_df: pd.DataFrame = original_df.copy()
        self.max_undo: int = max_undo
        self._undo_stack: List[pd.DataFrame] = []
        self.history: List[CleaningOperationRecord] = []

    def preview(self, operation: str, params: Dict[str, Any]) -> CleaningPreview:
        """Preview an operation on the current DataFrame."""
        return preview_cleaning_operation(self.current_df, operation, params)

    def apply(
        self,
        operation: str,
        params: Dict[str, Any],
        *,
        confirmed: bool = False,
    ) -> CleaningOperationRecord:
        """
        Apply a cleaning operation to `current_df` while pushing a snapshot to the
        undo stack. Destructive operations require `confirmed=True`.
        """
        preview = self.preview(operation, params)
        if preview.is_destructive and not confirmed:
            raise ValueError(
                f"Operation '{operation}' modifies/removes data destructively and requires explicit confirmation."
            )
        if preview.resulting_df.shape[0] == 0:
            raise ValueError("Operation would leave 0 rows remaining; aborted to protect dataset.")

        self._undo_stack.append(self.current_df.copy())
        if len(self._undo_stack) > self.max_undo:
            self._undo_stack.pop(0)

        self.current_df = preview.resulting_df
        record = CleaningOperationRecord(
            step=len(self.history) + 1,
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            operation=operation,
            summary=preview.summary,
            params=dict(params),
            rows_before=preview.rows_before,
            rows_after=preview.rows_after,
            cols_before=preview.cols_before,
            cols_after=preview.cols_after,
            is_destructive=preview.is_destructive,
        )
        self.history.append(record)
        log_event(
            "cleaning_applied",
            operation=operation,
            rows_before=record.rows_before,
            rows_after=record.rows_after,
            cols_before=record.cols_before,
            cols_after=record.cols_after,
        )
        return record

    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    def undo(self) -> bool:
        """Revert the most recent cleaning operation."""
        if not self._undo_stack:
            return False
        self.current_df = self._undo_stack.pop()
        if self.history:
            self.history.pop()
        log_event("cleaning_undo", remaining_steps=len(self.history))
        return True

    def reset(self) -> None:
        """Restore the preserved original dataset and clear cleaning history."""
        self.current_df = self.original_df.copy()
        self._undo_stack.clear()
        self.history.clear()
        log_event("cleaning_reset")

