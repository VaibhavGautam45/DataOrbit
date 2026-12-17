"""
core/data_quality.py
--------------------
Deterministic Data Quality Agent.
Assesses completeness, uniqueness, consistency, and validity without modifying
the dataset. Produces a transparent quality score and cleanly separates:
- Confirmed issues
- Potential issues
- Actionable recommendations
"""

from __future__ import annotations

import warnings as py_warnings
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd

from core.profiling import DatasetProfile, profile_dataset
from core.validation import is_string_dtype

_PLACEHOLDER_STRINGS = {
    "n/a", "na", "null", "none", "nan", "nil", "unknown", "missing",
    "?", "-", "--", "---", "tbd", "undefined", "#n/a", "#value!", "#ref!",
}
_POSITIVE_METRIC_HINTS = (
    "price", "revenue", "sales", "amount", "quantity", "qty", "count",
    "age", "employees", "salary", "cost", "duration", "length", "population",
)
_DATE_NAME_HINTS = ("date", "time", "timestamp", "created_at", "updated_at", "dob", "birth")


@dataclass
class QualityIssue:
    """Single detected confirmed or potential quality issue."""

    issue_id: str
    category: str
    title: str
    severity: str  # "high", "medium", "low"
    status: str  # "confirmed" or "potential"
    affected_columns: List[str]
    affected_records: int
    description: str
    recommendation: str
    suggested_operation: Optional[str] = None


@dataclass
class ScorePenalty:
    """Transparent explanation of a deduction from the 100-point quality score."""

    dimension: str
    reason: str
    points_deducted: float


@dataclass
class DataQualityReport:
    """Full transparent Data Quality Assessment report."""

    quality_score: float
    grade: str
    dimension_scores: Dict[str, float]
    penalty_breakdown: List[ScorePenalty]
    confirmed_issues: List[QualityIssue]
    potential_issues: List[QualityIssue]
    recommendations: List[str]
    summary_text: str


def _grade_from_score(score: float) -> str:
    if score >= 90:
        return "A (Excellent)"
    if score >= 75:
        return "B (Good)"
    if score >= 60:
        return "C (Fair)"
    if score >= 40:
        return "D (Poor)"
    return "F (Critical)"


def assess_data_quality(
    df: pd.DataFrame,
    profile: Optional[DatasetProfile] = None,
) -> DataQualityReport:
    """
    Run deterministic data quality checks on `df`. Never mutates `df`.
    """
    prof = profile or profile_dataset(df)
    total_rows = max(1, prof.total_rows)

    confirmed: List[QualityIssue] = []
    potential: List[QualityIssue] = []
    recommendations: List[str] = []
    penalties: List[ScorePenalty] = []

    # 1. Missing values (Confirmed)
    missing_cols = [p for p in prof.column_profiles if p.missing_count > 0]
    if missing_cols:
        total_missing_rows = int(df.isna().any(axis=1).sum())
        max_pct = max(p.missing_pct for p in missing_cols)
        sev = "high" if max_pct >= 30.0 else ("medium" if max_pct >= 5.0 else "low")
        affected_names = [p.name for p in sorted(missing_cols, key=lambda x: x.missing_pct, reverse=True)]
        rec = (
            "Impute numeric missing values with mean/median, fill categorical values with mode/custom text, "
            "or drop sparsely populated columns/rows in the Cleaning Workspace."
        )
        confirmed.append(
            QualityIssue(
                issue_id="missing_values",
                category="Completeness",
                title=f"Missing values in {len(missing_cols)} column(s)",
                severity=sev,
                status="confirmed",
                affected_columns=affected_names,
                affected_records=total_missing_rows,
                description=(
                    f"{prof.missing_cells:,} missing cells ({prof.missing_percentage:.2f}% of all cells) "
                    f"affecting {total_missing_rows:,} row(s). Highest missing rate: '{affected_names[0]}' ({max_pct:.1f}%)."
                ),
                recommendation=rec,
                suggested_operation="fill_missing",
            )
        )
        recommendations.append(rec)

    # 2. Duplicate rows (Confirmed)
    if prof.duplicate_rows > 0:
        sev = "high" if prof.duplicate_percentage >= 10.0 else ("medium" if prof.duplicate_percentage >= 1.0 else "low")
        rec = "Review and remove exact duplicate rows using 'Remove duplicates' in the Cleaning Workspace."
        confirmed.append(
            QualityIssue(
                issue_id="duplicate_rows",
                category="Uniqueness",
                title=f"{prof.duplicate_rows:,} exact duplicate row(s)",
                severity=sev,
                status="confirmed",
                affected_columns=list(df.columns),
                affected_records=prof.duplicate_rows,
                description=(
                    f"{prof.duplicate_rows:,} row(s) ({prof.duplicate_percentage:.2f}%) are exact duplicates "
                    "across all columns, which can inflate sums and counts."
                ),
                recommendation=rec,
                suggested_operation="remove_duplicates",
            )
        )
        recommendations.append(rec)

    # 3. Constant columns (Confirmed)
    if prof.constant_columns:
        rec = f"Consider dropping constant column(s) ({', '.join(prof.constant_columns)}) as they carry zero variance."
        confirmed.append(
            QualityIssue(
                issue_id="constant_columns",
                category="Informativeness",
                title=f"{len(prof.constant_columns)} constant / zero-variance column(s)",
                severity="low",
                status="confirmed",
                affected_columns=list(prof.constant_columns),
                affected_records=prof.total_rows,
                description=(
                    f"Column(s) {', '.join(prof.constant_columns)} contain at most one unique non-null value."
                ),
                recommendation=rec,
                suggested_operation="remove_columns",
            )
        )
        recommendations.append(rec)

    # 4. Column-level consistency, invalid dates, whitespace, placeholders, negative metrics, outliers, high cardinality
    inconsistent_type_cols: List[str] = []
    inconsistent_records = 0
    invalid_date_cols: List[str] = []
    invalid_date_records = 0
    whitespace_cols: List[str] = []
    whitespace_records = 0
    placeholder_cols: List[str] = []
    placeholder_records = 0
    negative_metric_cols: List[str] = []
    negative_metric_records = 0
    outlier_cols: List[str] = []
    outlier_records = 0
    high_card_cols: List[str] = []

    for col in df.columns:
        series = df[col]
        non_null = series.dropna()
        if non_null.empty:
            continue

        # Check object columns with mixed Python runtime types (e.g. int + str)
        if series.dtype == object:
            types_present = {type(v).__name__ for v in non_null.head(2000)}
            if len(types_present) > 1:
                inconsistent_type_cols.append(col)
                inconsistent_records += int(len(non_null))

        if is_string_dtype(series):
            str_vals = non_null.astype(str)
            # Trailing/leading whitespace
            has_ws = str_vals != str_vals.str.strip()
            ws_cnt = int(has_ws.sum())
            if ws_cnt > 0:
                whitespace_cols.append(col)
                whitespace_records += ws_cnt

            # Placeholder strings
            lowered = str_vals.str.strip().str.lower()
            ph_cnt = int(lowered.isin(_PLACEHOLDER_STRINGS).sum())
            if ph_cnt > 0:
                placeholder_cols.append(col)
                placeholder_records += ph_cnt

            # Mixed numeric & non-numeric strings (e.g., 'C' in numeric column)
            if col not in inconsistent_type_cols:
                parsed_num = pd.to_numeric(str_vals.str.strip(), errors="coerce")
                parseable_frac = float(parsed_num.notna().mean())
                if 0.5 <= parseable_frac < 1.0:
                    bad_cnt = int(parsed_num.isna().sum())
                    inconsistent_type_cols.append(col)
                    inconsistent_records += bad_cnt

            # Invalid dates in date-named or partially date-parseable columns
            col_lower = col.lower()
            looks_date_named = any(h in col_lower for h in _DATE_NAME_HINTS)
            if looks_date_named or col in prof.datetime_columns:
                with py_warnings.catch_warnings():
                    py_warnings.simplefilter("ignore", UserWarning)
                    parsed_dt = pd.to_datetime(str_vals.str.strip(), errors="coerce", format="mixed")
                bad_dt = int(parsed_dt.isna().sum())
                if 0 < bad_dt < len(non_null):
                    invalid_date_cols.append(col)
                    invalid_date_records += bad_dt

        # Negative values in typically positive numeric columns
        if pd.api.types.is_numeric_dtype(series.dtype) and not pd.api.types.is_bool_dtype(series.dtype):
            col_lower = col.lower()
            if any(h in col_lower for h in _POSITIVE_METRIC_HINTS):
                neg_cnt = int((non_null < 0).sum())
                if neg_cnt > 0:
                    negative_metric_cols.append(col)
                    negative_metric_records += neg_cnt

        # Statistical outliers from profile
        col_prof = next((p for p in prof.column_profiles if p.name == col), None)
        if col_prof and col_prof.outlier_count > 0 and not col_prof.is_potential_id:
            outlier_cols.append(col)
            outlier_records += col_prof.outlier_count

        # High cardinality non-ID categorical columns
        if col_prof and col_prof.role == "categorical" and not col_prof.is_potential_id:
            if prof.total_rows >= 20 and col_prof.unique_count > 50 and col_prof.cardinality_ratio > 0.70:
                high_card_cols.append(col)

    if inconsistent_type_cols:
        rec = (
            f"Convert {', '.join(inconsistent_type_cols)} to numeric or clean non-numeric placeholders "
            "using 'Convert data types' or 'Remove invalid records'."
        )
        confirmed.append(
            QualityIssue(
                issue_id="inconsistent_types",
                category="Consistency",
                title=f"Mixed or inconsistent data types in {len(inconsistent_type_cols)} column(s)",
                severity="medium",
                status="confirmed",
                affected_columns=inconsistent_type_cols,
                affected_records=inconsistent_records,
                description=(
                    f"Column(s) {', '.join(inconsistent_type_cols)} contain mixed value types or "
                    "non-numeric entries inside numeric-like text."
                ),
                recommendation=rec,
                suggested_operation="convert_dtype",
            )
        )
        recommendations.append(rec)

    if invalid_date_cols:
        rec = f"Parse and clean invalid date values in {', '.join(invalid_date_cols)}."
        confirmed.append(
            QualityIssue(
                issue_id="invalid_dates",
                category="Validity",
                title=f"Invalid or unparseable dates in {len(invalid_date_cols)} column(s)",
                severity="medium",
                status="confirmed",
                affected_columns=invalid_date_cols,
                affected_records=invalid_date_records,
                description=(
                    f"Found {invalid_date_records:,} non-null entry/entries in date column(s) "
                    f"{', '.join(invalid_date_cols)} that could not be parsed as valid dates."
                ),
                recommendation=rec,
                suggested_operation="remove_invalid_records",
            )
        )
        recommendations.append(rec)

    if whitespace_cols:
        rec = f"Run 'Trim whitespace' on {', '.join(whitespace_cols)} to avoid split group-by categories."
        confirmed.append(
            QualityIssue(
                issue_id="leading_trailing_whitespace",
                category="Consistency",
                title=f"Leading/trailing whitespace in {len(whitespace_cols)} column(s)",
                severity="low",
                status="confirmed",
                affected_columns=whitespace_cols,
                affected_records=whitespace_records,
                description=(
                    f"Detected {whitespace_records:,} cell(s) with extra leading or trailing spaces."
                ),
                recommendation=rec,
                suggested_operation="trim_whitespace",
            )
        )
        recommendations.append(rec)

    if placeholder_cols:
        rec = f"Replace placeholder tokens ('N/A', 'unknown', '-', etc.) in {', '.join(placeholder_cols)} with proper nulls."
        potential.append(
            QualityIssue(
                issue_id="suspicious_placeholders",
                category="Validity",
                title=f"Suspicious placeholder strings in {len(placeholder_cols)} column(s)",
                severity="medium",
                status="potential",
                affected_columns=placeholder_cols,
                affected_records=placeholder_records,
                description=(
                    f"Found {placeholder_records:,} string cell(s) matching common placeholder tokens "
                    "such as 'N/A', 'unknown', '-', or 'null'."
                ),
                recommendation=rec,
                suggested_operation="remove_invalid_records",
            )
        )
        recommendations.append(rec)

    if negative_metric_cols:
        rec = f"Verify whether negative values in {', '.join(negative_metric_cols)} represent refunds/credits or data entry errors."
        potential.append(
            QualityIssue(
                issue_id="negative_metrics",
                category="Validity",
                title=f"Negative values in positive-named metric(s): {', '.join(negative_metric_cols)}",
                severity="medium",
                status="potential",
                affected_columns=negative_metric_cols,
                affected_records=negative_metric_records,
                description=(
                    f"Detected {negative_metric_records:,} negative value(s) in column(s) whose names "
                    "typically indicate non-negative quantities."
                ),
                recommendation=rec,
                suggested_operation="filter_rows",
            )
        )
        recommendations.append(rec)

    if outlier_cols:
        rec = f"Inspect IQR statistical outliers in {', '.join(outlier_cols[:5])} before running mean-sensitive aggregations."
        potential.append(
            QualityIssue(
                issue_id="statistical_outliers",
                category="Distribution",
                title=f"Statistical outliers (1.5x IQR) in {len(outlier_cols)} column(s)",
                severity="low",
                status="potential",
                affected_columns=outlier_cols,
                affected_records=outlier_records,
                description=(
                    f"Detected {outlier_records:,} outlier data point(s) beyond 1.5x IQR across numeric columns."
                ),
                recommendation=rec,
                suggested_operation=None,
            )
        )
        recommendations.append(rec)

    if high_card_cols:
        rec = f"High-cardinality column(s) {', '.join(high_card_cols[:5])} may be free-text or secondary IDs; avoid grouping charts directly on them."
        potential.append(
            QualityIssue(
                issue_id="high_cardinality",
                category="Structure",
                title=f"High-cardinality categorical column(s): {len(high_card_cols)}",
                severity="low",
                status="potential",
                affected_columns=high_card_cols,
                affected_records=prof.total_rows,
                description=(
                    f"Column(s) {', '.join(high_card_cols)} have >70% unique values and >50 distinct categories."
                ),
                recommendation=rec,
                suggested_operation=None,
            )
        )

    # 5. Potentially malformed sparse rows (>50% missing in a row)
    if prof.total_columns >= 3:
        row_missing_frac = df.isna().mean(axis=1)
        malformed_rows = int((row_missing_frac >= 0.5).sum())
        if malformed_rows > 0:
            rec = "Inspect or remove mostly-empty malformed records (>=50% missing fields)."
            potential.append(
                QualityIssue(
                    issue_id="malformed_sparse_rows",
                    category="Completeness",
                    title=f"{malformed_rows:,} mostly-empty row(s) (>=50% missing)",
                    severity="medium" if malformed_rows / total_rows >= 0.05 else "low",
                    status="potential",
                    affected_columns=list(df.columns),
                    affected_records=malformed_rows,
                    description=(
                        f"{malformed_rows:,} record(s) are missing at least half of their column values."
                    ),
                    recommendation=rec,
                    suggested_operation="remove_invalid_records",
                )
            )
            recommendations.append(rec)

    # ------------------------------------------------------------------
    # Transparent Quality Score Calculation (0 - 100)
    # ------------------------------------------------------------------
    completeness_score = max(0.0, round(100.0 - prof.missing_percentage * 1.2, 2))
    uniqueness_score = max(0.0, round(100.0 - prof.duplicate_percentage * 1.5, 2))

    consistency_deduction = min(
        50.0,
        len(inconsistent_type_cols) * 10.0
        + len(whitespace_cols) * 4.0
        + len(prof.constant_columns) * 3.0,
    )
    consistency_score = max(0.0, round(100.0 - consistency_deduction, 2))

    validity_deduction = min(
        50.0,
        len(invalid_date_cols) * 10.0
        + len(placeholder_cols) * 6.0
        + len(negative_metric_cols) * 5.0
        + min(15.0, len(outlier_cols) * 2.5),
    )
    validity_score = max(0.0, round(100.0 - validity_deduction, 2))

    if prof.missing_percentage > 0:
        penalties.append(
            ScorePenalty(
                "Completeness",
                f"Missing cells ({prof.missing_percentage:.2f}%)",
                round(100.0 - completeness_score, 2),
            )
        )
    if prof.duplicate_percentage > 0:
        penalties.append(
            ScorePenalty(
                "Uniqueness",
                f"Duplicate rows ({prof.duplicate_percentage:.2f}%)",
                round(100.0 - uniqueness_score, 2),
            )
        )
    if consistency_deduction > 0:
        penalties.append(
            ScorePenalty(
                "Consistency",
                f"Type/whitespace/constant issues ({len(inconsistent_type_cols) + len(whitespace_cols) + len(prof.constant_columns)} cols)",
                round(consistency_deduction, 2),
            )
        )
    if validity_deduction > 0:
        penalties.append(
            ScorePenalty(
                "Validity",
                "Invalid dates, placeholders, negative metrics, or outliers",
                round(validity_deduction, 2),
            )
        )

    overall_score = round(
        0.35 * completeness_score
        + 0.25 * uniqueness_score
        + 0.20 * consistency_score
        + 0.20 * validity_score,
        1,
    )
    grade = _grade_from_score(overall_score)

    # Deduplicate recommendations while preserving order
    unique_recs: List[str] = list(dict.fromkeys(recommendations))
    if not unique_recs:
        unique_recs.append("Dataset looks clean and ready for statistical analysis and modeling.")

    summary_text = (
        f"Quality Score: {overall_score}/100 ({grade}). "
        f"Detected {len(confirmed)} confirmed issue(s) and {len(potential)} potential issue(s) "
        f"across {prof.total_rows:,} rows and {prof.total_columns:,} columns."
    )

    return DataQualityReport(
        quality_score=overall_score,
        grade=grade,
        dimension_scores={
            "Completeness": completeness_score,
            "Uniqueness": uniqueness_score,
            "Consistency": consistency_score,
            "Validity": validity_score,
        },
        penalty_breakdown=penalties,
        confirmed_issues=confirmed,
        potential_issues=potential,
        recommendations=unique_recs,
        summary_text=summary_text,
    )

