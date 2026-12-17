"""
core/profiling.py
-----------------
Deterministic dataset profiling engine.
Computes structural metadata, column profiles, missing-value breakdown,
numeric and categorical distributions, outlier indicators (IQR), identifier
detection, constant columns, memory usage, and correlation analysis.
"""

from __future__ import annotations

import warnings as py_warnings
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from core.ingestion import format_bytes
from core.validation import is_categorical_like, is_string_dtype

_ID_NAME_HINTS = ("id", "_id", "uuid", "guid", "code", "key", "index")


@dataclass
class ColumnProfile:
    """Deterministic profile for a single column."""

    name: str
    dtype: str
    role: str  # "numeric", "categorical", "datetime", "boolean", "identifier"
    non_null_count: int
    missing_count: int
    missing_pct: float
    unique_count: int
    cardinality_ratio: float
    is_constant: bool
    is_potential_id: bool
    sample_values: List[Any] = field(default_factory=list)
    mean: Optional[float] = None
    median: Optional[float] = None
    std: Optional[float] = None
    min_val: Optional[Any] = None
    q25: Optional[float] = None
    q75: Optional[float] = None
    max_val: Optional[Any] = None
    iqr: Optional[float] = None
    skewness: Optional[float] = None
    outlier_count: int = 0
    outlier_pct: float = 0.0
    top_value: Optional[str] = None
    top_freq: int = 0
    top_values: Dict[str, int] = field(default_factory=dict)


@dataclass
class DatasetProfile:
    """Complete deterministic profile of a DataFrame."""

    total_rows: int
    total_columns: int
    numeric_columns: List[str]
    categorical_columns: List[str]
    datetime_columns: List[str]
    boolean_columns: List[str]
    identifier_columns: List[str]
    constant_columns: List[str]
    missing_cells: int
    missing_percentage: float
    duplicate_rows: int
    duplicate_percentage: float
    complete_rows: int
    memory_usage_bytes: int
    memory_usage_display: str
    column_profiles: List[ColumnProfile]
    missing_summary: pd.DataFrame
    numeric_summary: pd.DataFrame
    numeric_distributions: Dict[str, Dict[str, Any]]
    categorical_distributions: Dict[str, Dict[str, int]]
    correlation_matrix: pd.DataFrame
    strong_correlations: List[Dict[str, Any]]
    datetime_summary: Dict[str, Dict[str, Any]]


def _is_datetime_parseable(series: pd.Series) -> bool:
    """Conservatively test if a string series looks like dates (requires >= 80% valid)."""
    if pd.api.types.is_datetime64_any_dtype(series.dtype):
        return True
    if not is_string_dtype(series):
        return False
    non_null = series.dropna()
    if non_null.empty:
        return False
    sample = non_null.head(100).astype(str).str.strip()
    # Skip purely numeric strings so IDs/years like "2024" aren't misclassified as dates
    if sample.str.fullmatch(r"-?\d+(\.\d+)?").mean() > 0.5:
        return False
    with py_warnings.catch_warnings():
        py_warnings.simplefilter("ignore", UserWarning)
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    return float(parsed.notna().mean()) >= 0.80


def _is_potential_identifier(col_name: str, series: pd.Series, total_rows: int) -> bool:
    """Identify columns likely serving as row identifiers."""
    if total_rows < 5:
        return False
    non_null = series.dropna()
    if non_null.empty:
        return False
    unique_ratio = len(non_null.unique()) / len(non_null)
    if unique_ratio < 0.98:
        return False
    lower = col_name.lower().strip()
    has_hint = any(lower == h or lower.endswith(h) or lower.startswith(f"{h}_") for h in _ID_NAME_HINTS)
    if has_hint:
        return True
    # Monotonic sequential integer starting at 0 or 1
    if pd.api.types.is_integer_dtype(series.dtype) and len(non_null) == total_rows:
        if series.is_monotonic_increasing and int(series.iloc[0]) in (0, 1):
            return True
    return False


def profile_dataset(df: pd.DataFrame, max_corr_cols: int = 20) -> DatasetProfile:
    """Compute a complete, deterministic profile of `df`."""
    total_rows = int(df.shape[0])
    total_columns = int(df.shape[1])
    total_cells = total_rows * total_columns

    missing_series = df.isna().sum()
    missing_cells = int(missing_series.sum())
    missing_pct_total = round((missing_cells / total_cells * 100.0) if total_cells else 0.0, 2)

    dup_rows = int(df.duplicated().sum())
    dup_pct = round((dup_rows / total_rows * 100.0) if total_rows else 0.0, 2)
    complete_rows = int(df.notna().all(axis=1).sum())

    mem_bytes = int(df.memory_usage(deep=True).sum())

    numeric_cols: List[str] = []
    categorical_cols: List[str] = []
    datetime_cols: List[str] = []
    boolean_cols: List[str] = []
    identifier_cols: List[str] = []
    constant_cols: List[str] = []
    column_profiles: List[ColumnProfile] = []
    numeric_distributions: Dict[str, Dict[str, Any]] = {}
    categorical_distributions: Dict[str, Dict[str, int]] = {}
    datetime_summary: Dict[str, Dict[str, Any]] = {}

    for col in df.columns:
        series = df[col]
        non_null = series.dropna()
        non_null_count = int(non_null.shape[0])
        missing_count = int(missing_series[col])
        missing_pct = round((missing_count / total_rows * 100.0) if total_rows else 0.0, 2)
        unique_count = int(series.nunique(dropna=True))
        card_ratio = round((unique_count / non_null_count) if non_null_count else 0.0, 4)
        is_constant = unique_count <= 1 and non_null_count > 0
        if is_constant:
            constant_cols.append(col)

        is_id = _is_potential_identifier(col, series, total_rows)
        if is_id:
            identifier_cols.append(col)

        sample_vals = [v.item() if hasattr(v, "item") else v for v in non_null.head(5).tolist()]

        # Classify column role
        if pd.api.types.is_bool_dtype(series.dtype):
            role = "boolean"
            boolean_cols.append(col)
        elif pd.api.types.is_datetime64_any_dtype(series.dtype):
            role = "datetime"
            datetime_cols.append(col)
        elif pd.api.types.is_numeric_dtype(series.dtype):
            role = "identifier" if is_id else "numeric"
            numeric_cols.append(col)
        elif _is_datetime_parseable(series):
            role = "datetime"
            datetime_cols.append(col)
        else:
            role = "identifier" if is_id else "categorical"
            if is_categorical_like(series) or not is_id:
                categorical_cols.append(col)

        prof = ColumnProfile(
            name=col,
            dtype=str(series.dtype),
            role=role,
            non_null_count=non_null_count,
            missing_count=missing_count,
            missing_pct=missing_pct,
            unique_count=unique_count,
            cardinality_ratio=card_ratio,
            is_constant=is_constant,
            is_potential_id=is_id,
            sample_values=sample_vals,
        )

        # Numeric statistics & IQR outliers
        if pd.api.types.is_numeric_dtype(series.dtype) and not pd.api.types.is_bool_dtype(series.dtype):
            clean_num = pd.to_numeric(non_null, errors="coerce").dropna()
            if not clean_num.empty:
                q25 = float(clean_num.quantile(0.25))
                q75 = float(clean_num.quantile(0.75))
                iqr = q75 - q25
                lower = q25 - 1.5 * iqr
                upper = q75 + 1.5 * iqr
                outliers = int(((clean_num < lower) | (clean_num > upper)).sum()) if iqr > 0 else 0
                std_val = float(clean_num.std(ddof=1)) if len(clean_num) > 1 else 0.0
                skew_val = float(clean_num.skew()) if len(clean_num) > 2 and std_val > 0 else 0.0

                prof.mean = round(float(clean_num.mean()), 4)
                prof.median = round(float(clean_num.median()), 4)
                prof.std = round(std_val, 4)
                prof.min_val = round(float(clean_num.min()), 4)
                prof.q25 = round(q25, 4)
                prof.q75 = round(q75, 4)
                prof.max_val = round(float(clean_num.max()), 4)
                prof.iqr = round(iqr, 4)
                prof.skewness = round(skew_val, 4)
                prof.outlier_count = outliers
                prof.outlier_pct = round((outliers / len(clean_num) * 100.0), 2)

                # Histogram distribution (deterministic numpy bins)
                counts, edges = np.histogram(clean_num.to_numpy(dtype=float), bins=min(12, max(1, unique_count)))
                numeric_distributions[col] = {
                    "counts": [int(c) for c in counts],
                    "bin_edges": [round(float(e), 4) for e in edges],
                    "outlier_count": outliers,
                }

        # Datetime statistics
        if role == "datetime":
            with py_warnings.catch_warnings():
                py_warnings.simplefilter("ignore", UserWarning)
                dt_series = (
                    series
                    if pd.api.types.is_datetime64_any_dtype(series.dtype)
                    else pd.to_datetime(series, errors="coerce", format="mixed")
                )
            valid_dt = dt_series.dropna()
            if not valid_dt.empty:
                min_dt = valid_dt.min()
                max_dt = valid_dt.max()
                prof.min_val = str(min_dt)
                prof.max_val = str(max_dt)
                datetime_summary[col] = {
                    "min": str(min_dt),
                    "max": str(max_dt),
                    "span_days": int((max_dt - min_dt).days),
                    "valid_count": int(len(valid_dt)),
                    "invalid_count": int(non_null_count - len(valid_dt)),
                }

        # Categorical / boolean distributions
        if role in ("categorical", "boolean") or (is_id and not pd.api.types.is_numeric_dtype(series.dtype)):
            if not non_null.empty:
                vc = non_null.astype(str).value_counts().head(10)
                top_dict = {str(k): int(v) for k, v in vc.items()}
                prof.top_values = top_dict
                first_k = next(iter(top_dict))
                prof.top_value = first_k
                prof.top_freq = top_dict[first_k]
                if role != "identifier":
                    categorical_distributions[col] = top_dict

        column_profiles.append(prof)

    # Missing summary table
    missing_rows = [
        {
            "Column": p.name,
            "Role": p.role,
            "Missing Count": p.missing_count,
            "Missing %": p.missing_pct,
            "Non-null Count": p.non_null_count,
        }
        for p in column_profiles
    ]
    missing_summary = pd.DataFrame(missing_rows).sort_values("Missing Count", ascending=False).reset_index(drop=True)

    # Numeric summary table
    num_rows = [
        {
            "Column": p.name,
            "Count": p.non_null_count,
            "Mean": p.mean,
            "Std": p.std,
            "Min": p.min_val,
            "25%": p.q25,
            "Median": p.median,
            "75%": p.q75,
            "Max": p.max_val,
            "Skew": p.skewness,
            "Outliers (IQR)": p.outlier_count,
        }
        for p in column_profiles
        if p.mean is not None
    ]
    numeric_summary = pd.DataFrame(num_rows)

    # Correlation overview (exclude boolean & pure constant columns)
    corr_candidates = [
        c for c in numeric_cols
        if c not in constant_cols and c not in identifier_cols
    ][:max_corr_cols]
    if len(corr_candidates) >= 2:
        corr_df = df[corr_candidates].corr(numeric_only=True).round(4)
        strong_pairs: List[Dict[str, Any]] = []
        cols_list = list(corr_df.columns)
        for i in range(len(cols_list)):
            for j in range(i + 1, len(cols_list)):
                val = corr_df.iloc[i, j]
                if pd.notna(val):
                    strong_pairs.append(
                        {
                            "column_a": cols_list[i],
                            "column_b": cols_list[j],
                            "correlation": round(float(val), 4),
                            "abs_correlation": round(abs(float(val)), 4),
                            "strength": (
                                "Strong"
                                if abs(float(val)) >= 0.7
                                else "Moderate"
                                if abs(float(val)) >= 0.4
                                else "Weak"
                            ),
                        }
                    )
        strong_pairs.sort(key=lambda x: x["abs_correlation"], reverse=True)
    else:
        corr_df = pd.DataFrame()
        strong_pairs = []

    return DatasetProfile(
        total_rows=total_rows,
        total_columns=total_columns,
        numeric_columns=numeric_cols,
        categorical_columns=categorical_cols,
        datetime_columns=datetime_cols,
        boolean_columns=boolean_cols,
        identifier_columns=identifier_cols,
        constant_columns=constant_cols,
        missing_cells=missing_cells,
        missing_percentage=missing_pct_total,
        duplicate_rows=dup_rows,
        duplicate_percentage=dup_pct,
        complete_rows=complete_rows,
        memory_usage_bytes=mem_bytes,
        memory_usage_display=format_bytes(mem_bytes),
        column_profiles=column_profiles,
        missing_summary=missing_summary,
        numeric_summary=numeric_summary,
        numeric_distributions=numeric_distributions,
        categorical_distributions=categorical_distributions,
        correlation_matrix=corr_df,
        strong_correlations=strong_pairs,
        datetime_summary=datetime_summary,
    )


def column_profiles_to_dataframe(profile: DatasetProfile) -> pd.DataFrame:
    """Convert ColumnProfile list into a clean display DataFrame."""
    rows = []
    for p in profile.column_profiles:
        rows.append(
            {
                "Column": p.name,
                "Type": p.dtype,
                "Role": p.role,
                "Non-null": p.non_null_count,
                "Missing": p.missing_count,
                "Missing %": p.missing_pct,
                "Unique": p.unique_count,
                "Outliers": p.outlier_count,
                "Constant": p.is_constant,
                "Potential ID": p.is_potential_id,
            }
        )
    return pd.DataFrame(rows)

