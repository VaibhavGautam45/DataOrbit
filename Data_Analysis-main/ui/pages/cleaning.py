"""
ui/pages/cleaning.py
--------------------
Interactive non-destructive Data Cleaning Workspace.
Supports preview before applying, before/after comparisons, destructive
operation confirmation, undo, reset to original, and operation history.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd
import streamlit as st

from core.cleaning import CleaningManager
from core.reporting import dataframe_to_csv_bytes
from core.validation import is_string_dtype
from ui.state import sync_cleaned_dataframe
from ui.theme import section_title


def render_cleaning_page() -> None:
    df: pd.DataFrame | None = st.session_state.get("df")
    if df is None:
        st.info("Load a dataset in **Data Upload** or **Dashboard** first.")
        return

    mgr: CleaningManager | None = st.session_state.get("cleaning_manager")
    if mgr is None:
        mgr = CleaningManager(df)
        st.session_state["cleaning_manager"] = mgr

    section_title(
        "Interactive Data Cleaning Workspace",
        "All changes are non-destructive and reversible. Original data is preserved.",
    )

    # Top status & undo/reset bar
    b1, b2, b3, b4, b5 = st.columns([1.2, 1.2, 1.2, 1, 1.2])
    b1.metric("Current Rows", f"{mgr.current_df.shape[0]:,}", delta=mgr.current_df.shape[0] - mgr.original_df.shape[0])
    b2.metric("Current Columns", f"{mgr.current_df.shape[1]:,}", delta=mgr.current_df.shape[1] - mgr.original_df.shape[1])
    b3.metric("Missing Cells", f"{int(mgr.current_df.isna().sum().sum()):,}")
    if b4.button("Undo", icon=":material/undo:", disabled=not mgr.can_undo(), width="stretch"):
        mgr.undo()
        sync_cleaned_dataframe(mgr.current_df)
        st.rerun()
    if b5.button("Reset to Original", icon=":material/restart_alt:", disabled=len(mgr.history) == 0, width="stretch"):
        mgr.reset()
        sync_cleaned_dataframe(mgr.current_df)
        st.rerun()

    st.write("")
    op_labels = {
        "remove_duplicates": "Remove Duplicate Rows",
        "fill_missing": "Handle Missing Values",
        "rename_column": "Rename Column",
        "remove_columns": "Remove Columns",
        "convert_dtype": "Convert Data Type",
        "trim_whitespace": "Trim Whitespace",
        "normalize_text": "Normalize Text",
        "filter_rows": "Filter Rows",
        "remove_invalid_records": "Remove Invalid Records",
    }

    with st.container(border=True):
        op = st.selectbox(
            "Select cleaning operation",
            list(op_labels.keys()),
            format_func=lambda k: op_labels[k],
        )

        params: Dict[str, Any] = {}
        cols = list(mgr.current_df.columns)
        text_cols = [c for c in cols if is_string_dtype(mgr.current_df[c])]
        num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(mgr.current_df[c].dtype)]

        if op == "remove_duplicates":
            c1, c2 = st.columns(2)
            subset = c1.multiselect("Columns to check (empty = all columns)", cols)
            keep = c2.selectbox("Which duplicate to keep", ["first", "last"])
            params = {"subset": subset, "keep": keep}

        elif op == "fill_missing":
            cols_with_na = [c for c in cols if mgr.current_df[c].isna().any()]
            c1, c2, c3 = st.columns(3)
            target_cols = c1.multiselect("Target column(s)", cols, default=cols_with_na[:1])
            strategy = c2.selectbox(
                "Strategy",
                ["mean", "median", "mode", "custom", "ffill", "bfill", "drop_rows"],
                help="Mean/median for numeric columns; mode/custom for categorical or any column.",
            )
            custom_val = c3.text_input("Custom fill value (if strategy=custom)", "")
            params = {"columns": target_cols, "strategy": strategy, "custom_value": custom_val}

        elif op == "rename_column":
            c1, c2 = st.columns(2)
            old_name = c1.selectbox("Column to rename", cols)
            new_name = c2.text_input("New column name", value=old_name)
            params = {"old_name": old_name, "new_name": new_name}

        elif op == "remove_columns":
            target_cols = st.multiselect("Columns to drop", cols)
            params = {"columns": target_cols}

        elif op == "convert_dtype":
            c1, c2 = st.columns(2)
            col = c1.selectbox("Column", cols)
            target_type = c2.selectbox("Target type", ["numeric", "integer", "string", "datetime", "boolean", "category"])
            params = {"column": col, "target_type": target_type}

        elif op == "trim_whitespace":
            target_cols = st.multiselect("Text columns (empty = all text columns)", text_cols, default=text_cols)
            params = {"columns": target_cols}

        elif op == "normalize_text":
            c1, c2 = st.columns(2)
            target_cols = c1.multiselect("Text column(s)", text_cols, default=text_cols[:1])
            mode = c2.selectbox("Normalization mode", ["lower", "upper", "title", "collapse_spaces"])
            params = {"columns": target_cols, "mode": mode}

        elif op == "filter_rows":
            c1, c2, c3 = st.columns(3)
            col = c1.selectbox("Column", cols)
            operator = c2.selectbox(
                "Condition",
                ["==", "!=", ">", ">=", "<", "<=", "contains", "not_contains", "is_null", "not_null"],
            )
            val = c3.text_input("Value (ignored for is_null / not_null)", "")
            params = {"column": col, "operator": operator, "value": val}

        elif op == "remove_invalid_records":
            c1, c2 = st.columns(2)
            rule = c1.selectbox(
                "Validation rule",
                ["non_numeric_in_column", "invalid_dates_in_column", "sparse_rows"],
            )
            if rule == "sparse_rows":
                frac = c2.slider("Minimum populated fraction to keep row", 0.1, 0.95, 0.5, 0.05)
                params = {"rule": rule, "min_non_null_fraction": frac}
            else:
                col = c2.selectbox("Column to validate", cols)
                params = {"rule": rule, "column": col}

        if st.button("Preview Operation", type="secondary", icon=":material/visibility:"):
            try:
                prev = mgr.preview(op, params)
                st.session_state["cleaning_preview"] = (op, params, prev)
            except ValueError as exc:
                st.session_state["cleaning_preview"] = None
                st.error(str(exc), icon=":material/error:")

    # Preview & Confirmation panel
    preview_bundle = st.session_state.get("cleaning_preview")
    if preview_bundle is not None:
        prev_op, prev_params, prev = preview_bundle
        with st.container(border=True):
            section_title("Before / After Preview", prev.summary)
            p1, p2, p3, p4 = st.columns(4)
            p1.metric("Rows", f"{prev.rows_after:,}", delta=prev.rows_after - prev.rows_before)
            p2.metric("Columns", f"{prev.cols_after:,}", delta=prev.cols_after - prev.cols_before)
            p3.metric("Missing Cells", f"{prev.missing_after:,}", delta=prev.missing_after - prev.missing_before)
            p4.metric("Destructive?", "Yes (Confirm)" if prev.is_destructive else "No")

            for w in prev.warnings:
                st.warning(w, icon=":material/warning:")

            st.dataframe(prev.resulting_df.head(20), width="stretch", height=230)

            confirm_ok = True
            if prev.is_destructive:
                confirm_ok = st.checkbox(
                    "I understand this operation removes or alters records/columns and want to apply it.",
                    key=f"confirm_{prev_op}_{len(mgr.history)}",
                )

            c_apply, c_cancel = st.columns([1, 4])
            if c_apply.button("Apply Operation", type="primary", icon=":material/check:", disabled=not confirm_ok):
                try:
                    mgr.apply(prev_op, prev_params, confirmed=True)
                    sync_cleaned_dataframe(mgr.current_df)
                    st.success("Cleaning operation applied.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc), icon=":material/error:")

            if c_cancel.button("Discard Preview", icon=":material/close:"):
                st.session_state["cleaning_preview"] = None
                st.rerun()

    # Operation history & export
    st.write("")
    c_hist, c_exp = st.columns([3, 1])
    with c_hist:
        with st.expander(f"Operation History ({len(mgr.history)} step(s))", expanded=bool(mgr.history)):
            if not mgr.history:
                st.caption("No cleaning transformations applied yet.")
            else:
                hist_df = pd.DataFrame(
                    [
                        {
                            "Step": r.step,
                            "Timestamp": r.timestamp,
                            "Operation": r.operation,
                            "Summary": r.summary,
                            "Rows": f"{r.rows_before} -> {r.rows_after}",
                            "Cols": f"{r.cols_before} -> {r.cols_after}",
                        }
                        for r in mgr.history
                    ]
                )
                st.dataframe(hist_df, width="stretch", hide_index=True)

    with c_exp:
        st.download_button(
            "Download Cleaned CSV",
            data=dataframe_to_csv_bytes(mgr.current_df),
            file_name=f"cleaned_{st.session_state.get('file_name', 'dataset.csv')}.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

