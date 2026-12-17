"""
ui/pages/profiling.py
---------------------
Advanced Deterministic Dataset Profiling page.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.profiling import column_profiles_to_dataframe
from ui.state import get_active_profile
from ui.theme import section_title


def render_profiling_page() -> None:
    df: pd.DataFrame | None = st.session_state.get("df")
    if df is None:
        st.info("Load a dataset in **Data Upload** or **Dashboard** first.")
        return

    prof = get_active_profile()
    section_title("Advanced Dataset Profiling", f"Deterministic statistical profile of {st.session_state.get('file_name')}")

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Rows", f"{prof.total_rows:,}")
    m2.metric("Columns", f"{prof.total_columns:,}")
    m3.metric("Numeric", f"{len(prof.numeric_columns)}")
    m4.metric("Categorical", f"{len(prof.categorical_columns)}")
    m5.metric("Datetime", f"{len(prof.datetime_columns)}")
    m6.metric("Boolean", f"{len(prof.boolean_columns)}")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Missing Cells", f"{prof.missing_cells:,} ({prof.missing_percentage:.1f}%)")
    c2.metric("Duplicate Rows", f"{prof.duplicate_rows:,} ({prof.duplicate_percentage:.1f}%)")
    c3.metric("Constant Columns", f"{len(prof.constant_columns)}")
    c4.metric("Potential ID Columns", f"{len(prof.identifier_columns)}")

    if prof.constant_columns:
        st.info(f"Constant columns (<=1 unique value): {', '.join(prof.constant_columns)}")
    if prof.identifier_columns:
        st.info(f"Potential identifier columns: {', '.join(prof.identifier_columns)}")

    t_cols, t_miss, t_num, t_cat, t_corr = st.tabs(
        [
            ":material/view_column: Column Profile",
            ":material/rule: Missing Values",
            ":material/bar_chart: Numeric Distributions",
            ":material/category: Categorical Distributions",
            ":material/grid_on: Correlations",
        ]
    )

    with t_cols:
        col_df = column_profiles_to_dataframe(prof)
        st.dataframe(
            col_df,
            width="stretch",
            hide_index=True,
            column_config={
                "Missing %": st.column_config.ProgressColumn("Missing %", min_value=0, max_value=100, format="%.1f%%"),
            },
        )
        if prof.datetime_summary:
            st.markdown("**Datetime Columns Summary**")
            dt_rows = [{"Column": k, **v} for k, v in prof.datetime_summary.items()]
            st.dataframe(pd.DataFrame(dt_rows), width="stretch", hide_index=True)

    with t_miss:
        st.caption(f"Complete rows without any nulls: {prof.complete_rows:,} / {prof.total_rows:,}")
        st.dataframe(
            prof.missing_summary,
            width="stretch",
            hide_index=True,
            column_config={
                "Missing %": st.column_config.ProgressColumn("Missing %", min_value=0, max_value=100, format="%.2f%%"),
            },
        )

    with t_num:
        if prof.numeric_summary.empty:
            st.info("No numeric columns detected.")
        else:
            st.dataframe(prof.numeric_summary, width="stretch", hide_index=True)
            chosen_num = st.selectbox("Inspect numeric distribution", list(prof.numeric_distributions.keys()))
            if chosen_num:
                dist = prof.numeric_distributions[chosen_num]
                edges = dist["bin_edges"]
                labels = [f"{edges[i]:.2f}..{edges[i+1]:.2f}" for i in range(len(dist["counts"]))]
                chart_df = pd.DataFrame({"Bin": labels, "Count": dist["counts"]}).set_index("Bin")
                st.bar_chart(chart_df)

    with t_cat:
        if not prof.categorical_distributions:
            st.info("No non-identifier categorical columns detected.")
        else:
            chosen_cat = st.selectbox("Inspect categorical frequencies", list(prof.categorical_distributions.keys()))
            if chosen_cat:
                dist_dict = prof.categorical_distributions[chosen_cat]
                cat_df = pd.DataFrame(list(dist_dict.items()), columns=["Category", "Count"])
                c_left, c_right = st.columns([1, 2])
                c_left.dataframe(cat_df, width="stretch", hide_index=True)
                c_right.bar_chart(cat_df.set_index("Category"))

    with t_corr:
        if prof.correlation_matrix.empty:
            st.info("At least 2 non-constant numeric columns are required for correlation analysis.")
        else:
            st.markdown("**Strongest Pairwise Correlations (Pearson r)**")
            st.dataframe(pd.DataFrame(prof.strong_correlations), width="stretch", hide_index=True)
            st.markdown("**Correlation Matrix**")
            st.dataframe(prof.correlation_matrix, width="stretch")

