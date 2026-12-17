"""
ui/pages/dashboard.py
---------------------
Executive Dashboard page: KPI cards, quick pipeline overview, quality snapshot,
sample/upload quick-start when empty, and direct workspace shortcuts.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.ingestion import list_sample_datasets
from ui.components.pipeline_view import render_pipeline_diagram
from ui.state import get_active_profile, get_active_quality, set_dataset
from ui.theme import render_hero, section_title

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _go(page: str) -> None:
    st.session_state["nav_page"] = page
    st.rerun()


def render_dashboard_page() -> None:
    render_hero()
    df = st.session_state.get("df")

    if df is None:
        cols = st.columns(3)
        cards = [
            ("Step 1", "Ingest Any Dataset", "Upload CSV, TSV, XLSX, XLS, or JSON files, or load a bundled sample dataset."),
            ("Step 2", "Profile, Audit & Clean", "Inspect statistical distributions, transparent quality scores, and clean non-destructively."),
            ("Step 3", "Query, Visualize & Export", "Run the 9-agent LangGraph pipeline, ask conversational questions, and export PDF/Markdown."),
        ]
        for col, (step, title, text) in zip(cols, cards):
            col.markdown(
                f"""
                <div class="do-card">
                    <div class="do-card-step">{step}</div>
                    <div class="do-card-title">{title}</div>
                    <p class="do-card-text">{text}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.write("")
        with st.container(border=True):
            section_title("Quick Start", "Jump straight in with a bundled sample dataset or go to Data Upload.")
            samples = list_sample_datasets(DATA_DIR)
            c1, c2, c3 = st.columns([2, 1, 1])
            if samples:
                chosen = c1.selectbox(
                    "Sample dataset",
                    samples,
                    format_func=lambda p: p.name,
                    label_visibility="collapsed",
                )
                if c2.button("Load Sample", type="primary", icon=":material/download:", width="stretch"):
                    if set_dataset(chosen, chosen.name):
                        st.rerun()
            if c3.button("Upload File", icon=":material/upload_file:", width="stretch"):
                _go("Data Upload")

            if st.session_state.get("load_error"):
                st.error(st.session_state["load_error"], icon=":material/error:")

        st.write("")
        with st.container(border=True):
            section_title(
                "9-Agent Orchestration Pipeline",
                "Conditional routing + parallel Statistics, Query, and Visualization execution.",
            )
            render_pipeline_diagram()
        return

    # Active dataset dashboard
    meta = st.session_state.get("dataset_metadata")
    prof = get_active_profile()
    qual = get_active_quality()

    section_title(
        "Executive Dataset Overview",
        f"Active dataset: {st.session_state.get('file_name')} ({meta.file_format if meta else 'DataFrame'})",
    )

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Rows", f"{prof.total_rows:,}")
    m2.metric("Columns", f"{prof.total_columns:,}")
    m3.metric("Quality Score", f"{qual.quality_score}/100")
    m4.metric("Missing Cells", f"{prof.missing_percentage:.1f}%")
    m5.metric("Duplicates", f"{prof.duplicate_rows:,}")
    m6.metric("Memory", prof.memory_usage_display)

    st.write("")
    c_left, c_right = st.columns([3, 2])
    with c_left:
        with st.container(border=True):
            section_title("Dataset Preview", f"First {min(25, len(df))} rows")
            st.dataframe(df.head(25), width="stretch", height=290)
    with c_right:
        with st.container(border=True):
            section_title("Data Quality Snapshot", qual.grade)
            for dim, sc in qual.dimension_scores.items():
                st.progress(min(100, max(0, int(sc))) / 100.0, text=f"{dim}: {sc}/100")
            st.caption(
                f"{len(qual.confirmed_issues)} confirmed issue(s) · "
                f"{len(qual.potential_issues)} potential issue(s)"
            )
            b1, b2 = st.columns(2)
            if b1.button("Inspect Quality", icon=":material/verified_user:", width="stretch"):
                _go("Data Quality")
            if b2.button("Clean Data", icon=":material/cleaning_services:", width="stretch"):
                _go("Data Cleaning")

    st.write("")
    with st.container(border=True):
        section_title("Quick Workspace Actions")
        a1, a2, a3, a4 = st.columns(4)
        if a1.button("Ask AI Analyst", type="primary", icon=":material/psychology:", width="stretch"):
            _go("AI Analyst")
        if a2.button("Deep Profiling", icon=":material/query_stats:", width="stretch"):
            _go("Data Profiling")
        if a3.button("Visualization Studio", icon=":material/monitoring:", width="stretch"):
            _go("Visualizations")
        if a4.button("Generate Report", icon=":material/description:", width="stretch"):
            _go("Reports")

    result = st.session_state.get("result")
    if result:
        st.write("")
        with st.container(border=True):
            section_title("Latest Multi-Agent Pipeline Run")
            done_nodes = {t["node"] for t in (result.get("execution_trace") or [])}
            render_pipeline_diagram(done_nodes)

