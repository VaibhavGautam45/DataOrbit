"""
ui/pages/visualizations.py
--------------------------
Advanced Visualization Studio supporting 10 chart types, auto-recommendation,
manual customization, multi-chart gallery, and PNG downloads.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from core.visualization import (
    SUPPORTED_CHART_TYPES,
    ChartSpec,
    recommend_charts,
    render_chart,
)
from ui.state import get_active_profile, get_studio_chart_dir
from ui.theme import get_theme_mode, section_title

CHART_LABELS = {
    "bar": "Bar Chart",
    "horizontal_bar": "Horizontal Bar Chart",
    "line": "Line Chart",
    "area": "Area Chart",
    "histogram": "Histogram",
    "pie": "Pie Chart",
    "scatter": "Scatter Plot",
    "box": "Box Plot",
    "heatmap": "Heatmap (2D Category)",
    "correlation_matrix": "Correlation Matrix",
}


def render_visualizations_page() -> None:
    df: pd.DataFrame | None = st.session_state.get("df")
    if df is None:
        st.info("Load a dataset in **Data Upload** or **Dashboard** first.")
        return

    prof = get_active_profile()
    section_title(
        "Visualization Studio",
        "Auto-recommended charts + custom builder across 10 analytical chart types.",
    )

    chart_dir = get_studio_chart_dir()
    all_cols = list(df.columns)
    num_cols = prof.numeric_columns
    cat_cols = prof.categorical_columns

    with st.container(border=True):
        section_title("Chart Builder", "Build custom charts or auto-generate recommended visualizations.")
        c1, c2, c3, c4 = st.columns(4)
        ctype = c1.selectbox("Chart type", list(SUPPORTED_CHART_TYPES), format_func=lambda k: CHART_LABELS[k])
        x_col = c2.selectbox("X / Category / Primary column", ["(None)"] + all_cols, index=1 if all_cols else 0)
        y_col = c3.selectbox(
            "Y / Numeric metric column",
            ["(None)"] + num_cols + [c for c in all_cols if c not in num_cols],
            index=1 if num_cols else 0,
        )
        color_col = c4.selectbox("Secondary group (Heatmap)", ["(None)"] + cat_cols + all_cols)

        c5, c6, c7, c8 = st.columns([2, 1, 1, 1])
        custom_title = c5.text_input("Custom title (optional)", "")
        agg = c6.selectbox("Aggregation", ["sum", "mean", "median", "count"])
        top_n = c7.number_input("Top categories", min_value=3, max_value=30, value=10)
        bins = c8.number_input("Histogram bins", min_value=5, max_value=60, value=18)

        b1, b2, b3 = st.columns([1.4, 1.8, 1])
        add_btn = b1.button("Generate Chart", type="primary", icon=":material/add_chart:", width="stretch")
        auto_btn = b2.button("Auto-Recommend Suite", icon=":material/auto_awesome:", width="stretch")
        clear_btn = b3.button("Clear Gallery", icon=":material/delete_sweep:", width="stretch")

    if clear_btn:
        st.session_state["studio_charts"] = []
        st.rerun()

    if add_btn:
        spec = ChartSpec(
            chart_type=ctype,
            title=custom_title.strip(),
            x_col=None if x_col == "(None)" else x_col,
            y_col=None if y_col == "(None)" else y_col,
            color_col=None if color_col == "(None)" else color_col,
            aggregation=agg,
            top_n=int(top_n),
            bins=int(bins),
            theme=get_theme_mode(),
        )
        try:
            art = render_chart(df, spec, chart_dir)
            st.session_state["studio_charts"].insert(
                0,
                {"title": art.title, "path": art.path, "chart_type": art.chart_type, "description": art.description},
            )
        except ValueError as exc:
            st.error(f"Could not generate chart: {exc}", icon=":material/error:")

    if auto_btn:
        specs = recommend_charts(df, profile=prof, theme=get_theme_mode())
        generated = []
        for s in specs:
            try:
                art = render_chart(df, s, chart_dir)
                generated.append(
                    {"title": art.title, "path": art.path, "chart_type": art.chart_type, "description": art.description}
                )
            except ValueError:
                continue
        if generated:
            st.session_state["studio_charts"] = generated + st.session_state["studio_charts"]
        else:
            st.warning("Could not auto-recommend charts for the available columns.")

    # Combine studio charts and pipeline charts for viewing
    gallery = st.session_state.get("studio_charts") or []
    pipeline_charts = (st.session_state.get("result") or {}).get("charts") or []
    combined = gallery + [c for c in pipeline_charts if c not in gallery]

    if not combined:
        st.info("Click **Auto-Recommend Suite** or configure a chart above to visualize your dataset.")
        return

    st.write("")
    cols = st.columns(2)
    for idx, ch in enumerate(combined):
        p = Path(ch["path"])
        if not p.exists():
            continue
        with cols[idx % 2].container(border=True):
            st.markdown(f"**{ch['title']}**")
            st.image(str(p), width="stretch")
            if ch.get("description"):
                st.caption(ch["description"])
            st.download_button(
                "Download PNG",
                data=p.read_bytes(),
                file_name=p.name,
                mime="image/png",
                icon=":material/download:",
                key=f"dl_chart_{idx}_{p.name}",
            )

