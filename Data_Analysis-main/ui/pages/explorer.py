"""
ui/pages/explorer.py
--------------------
Interactive Data Explorer: column filtering, text search, row slicing, and CSV export.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.reporting import dataframe_to_csv_bytes
from ui.theme import section_title


def render_explorer_page() -> None:
    df: pd.DataFrame | None = st.session_state.get("df")
    if df is None:
        st.info("Load a dataset in **Data Upload** or **Dashboard** first.")
        return

    section_title("Data Explorer", f"Interactive table view for {st.session_state.get('file_name')}")

    with st.container(border=True):
        c1, c2, c3 = st.columns([2, 2, 1])
        selected_cols = c1.multiselect(
            "Visible columns",
            list(df.columns),
            default=list(df.columns[: min(12, len(df.columns))]),
        )
        search_text = c2.text_input("Quick row search (case-insensitive across visible text)", placeholder="Type keyword...")
        max_rows = c3.number_input("Max rows", min_value=10, max_value=5000, value=min(250, len(df)), step=50)

    cols_to_show = selected_cols or list(df.columns)
    view_df = df[cols_to_show]

    if search_text.strip():
        needle = search_text.strip().lower()
        mask = pd.Series(False, index=view_df.index)
        for col in cols_to_show:
            mask = mask | view_df[col].astype(str).str.lower().str.contains(needle, na=False, regex=False)
        view_df = view_df.loc[mask]

    st.caption(f"Showing {min(int(max_rows), len(view_df)):,} of {len(view_df):,} matching row(s) (total dataset: {len(df):,}).")
    st.dataframe(view_df.head(int(max_rows)), width="stretch", height=430)

    st.download_button(
        "Download Explorer View (CSV)",
        data=dataframe_to_csv_bytes(view_df.head(int(max_rows))),
        file_name="dataorbit_explorer_view.csv",
        mime="text/csv",
        icon=":material/download:",
    )

