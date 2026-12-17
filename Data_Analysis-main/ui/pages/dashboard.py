"""
ui/pages/dashboard.py
---------------------
GlassDash-Inspired Executive Dashboard:
- Top bar with Dashboard Overview title + contextual query search
- 4 frosted glass KPI cards with glowing icon badges & status pills
- Asymmetric 2.2 : 1 middle row: Multi-series Analytics Chart + Activity/Insights Feed
- Full-width Dataset Preview & Health glass card
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from agent import agents
from core.ingestion import list_sample_datasets
from core.insights import compute_grounded_insights
from core.validation import escape_html
from core.visualization import ChartSpec, recommend_charts, render_chart
from ui.components.pipeline_view import render_pipeline_diagram
from ui.state import (
    get_active_profile,
    get_active_quality,
    get_studio_chart_dir,
    set_dataset,
)
from ui.theme import get_theme_mode, render_hero, render_kpi_card, section_title

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _go(page: str) -> None:
    st.session_state["nav_page"] = page
    st.rerun()


def _render_single_dash_chart(df, prof, theme: str, view_mode: str):
    """Render and cache the primary dashboard analytics chart for the chosen view."""
    ver = st.session_state.get("dataset_version", 0)
    cache_key = f"dash_main_{ver}_{theme}_{view_mode}"
    cached = st.session_state.get("dashboard_chart_cache") or {}
    if cached.get("key") == cache_key and cached.get("path") and Path(cached["path"]).exists():
        return cached

    chart_dir = get_studio_chart_dir()
    num_cols = [c for c in prof.numeric_columns if c not in prof.identifier_columns and c not in prof.constant_columns]
    cat_cols = [c for c in prof.categorical_columns if c not in prof.identifier_columns and c not in prof.constant_columns]
    best_cat = None
    if cat_cols:
        best_cat = sorted(
            (p for p in prof.column_profiles if p.name in cat_cols),
            key=lambda p: abs(p.unique_count - 8),
        )[0].name
    primary_num = num_cols[0] if num_cols else None

    spec = None
    if view_mode == "Trend" and prof.datetime_columns and primary_num:
        spec = ChartSpec("area", x_col=prof.datetime_columns[0], y_col=primary_num, aggregation="sum", theme=theme)
    elif view_mode == "Distribution" and primary_num:
        spec = ChartSpec("histogram", x_col=primary_num, theme=theme)
    elif best_cat:
        spec = ChartSpec("bar", x_col=best_cat, y_col=primary_num, aggregation="sum" if primary_num else "count", top_n=10, theme=theme)
    else:
        recs = recommend_charts(df, profile=prof, theme=theme)
        spec = recs[0] if recs else None

    if spec is None:
        return None

    try:
        art = render_chart(df, spec, chart_dir)
        data = {"key": cache_key, "title": art.title, "path": art.path, "description": art.description}
        st.session_state["dashboard_chart_cache"] = data
        return data
    except ValueError:
        return None


def render_dashboard_page() -> None:
    df = st.session_state.get("df")

    if df is None:
        render_hero()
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
            section_title("Quick Start", "Load a bundled sample dataset or open the drag-and-drop uploader.")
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

        health = st.session_state.get("provider_health") or agents.check_provider_health(ping_live=False)
        st.caption(
            f"Provider Health: **{health.provider} ({health.model})** — {health.status_label} · "
            "Deterministic profiling, quality, cleaning, and visualizations always work offline."
        )
        return

    # ------------------------------------------------------------------
    # Active Dataset — GlassDash-Inspired Layout
    # ------------------------------------------------------------------
    meta = st.session_state.get("dataset_metadata")
    prof = get_active_profile()
    qual = get_active_quality()
    theme = get_theme_mode()
    file_name = st.session_state.get("file_name") or "Active Dataset"

    # Top Header Bar: Title + Contextual Search
    top_l, top_r = st.columns([2.2, 1.3])
    with top_l:
        st.markdown(
            f"""
            <div class="do-topbar-title">Dashboard Overview</div>
            <div class="do-topbar-sub">Active dataset: {escape_html(file_name)} ({escape_html(meta.file_format if meta else 'DataFrame')}) · {prof.memory_usage_display}</div>
            """,
            unsafe_allow_html=True,
        )
    with top_r:
        sq1, sq2 = st.columns([3, 1.2])
        quick_q = sq1.text_input(
            "Search or ask AI",
            placeholder="Search or ask a question...",
            label_visibility="collapsed",
            key="dash_quick_query",
        )
        if sq2.button("Ask AI", type="primary", icon=":material/search:", width="stretch"):
            if quick_q.strip():
                st.session_state["question_input"] = quick_q.strip()
            _go("AI Analyst")

    st.write("")

    # Row 1: 4 Glass KPI Cards with glowing icon badges
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Total Records",
            f"{prof.total_rows:,}",
            f"{prof.complete_rows:,} complete",
            badge_tone="ok",
            icon_glyph="⊞",
            icon_tone="emerald",
        )
    with k2:
        render_kpi_card(
            "Columns",
            f"{prof.total_columns}",
            f"{len(prof.numeric_columns)} num · {len(prof.categorical_columns)} cat",
            badge_tone="ok",
            icon_glyph="◫",
            icon_tone="gold",
        )
    with k3:
        q_tone = "ok" if qual.quality_score >= 80 else ("warn" if qual.quality_score >= 60 else "bad")
        render_kpi_card(
            "Quality Score",
            f"{qual.quality_score}/100",
            qual.grade,
            badge_tone=q_tone,
            icon_glyph="✦",
            icon_tone="teal",
        )
    with k4:
        m_tone = "ok" if prof.missing_percentage < 2 else ("warn" if prof.missing_percentage < 15 else "bad")
        render_kpi_card(
            "Missing & Dupes",
            f"{prof.missing_percentage:.1f}%",
            f"{prof.duplicate_rows:,} duplicate rows",
            badge_tone=m_tone,
            icon_glyph="△",
            icon_tone="coral",
        )

    st.write("")

    # Row 2: Asymmetric 2.2 : 1 -> Main Analytics Chart (left) + Recent Activity / Insights (right)
    col_chart, col_feed = st.columns([2.2, 1.0])

    with col_chart:
        with st.container(border=True):
            hc_l, hc_r = st.columns([2, 1.4])
            with hc_l:
                section_title("Dataset Analytics", "Primary category, trend, and distribution overview")
            with hc_r:
                view_opts = ["Bar", "Distribution"]
                if prof.datetime_columns:
                    view_opts.insert(1, "Trend")
                view_mode = st.segmented_control(
                    "Chart view",
                    options=view_opts,
                    default=view_opts[0],
                    label_visibility="collapsed",
                    width="stretch",
                    key="dash_chart_view",
                ) or view_opts[0]

            chart_info = _render_single_dash_chart(df, prof, theme, view_mode)
            if chart_info:
                st.image(chart_info["path"], width="stretch")
                st.caption(chart_info["description"])
            else:
                st.info("Open **Visualizations** to build custom charts for this dataset.")

    with col_feed:
        with st.container(border=True):
            section_title("Recent Insights & Activity", "Grounded findings & latest queries")
            bundle = compute_grounded_insights(df, profile=prof, quality=qual)
            tones = ["emerald", "gold", "coral", "teal"]
            feed_items = []

            history = st.session_state.get("history") or []
            for turn in reversed(history[-2:]):
                feed_items.append(
                    ("Q", turn["question"][:48], turn["answer"][:68] + ("..." if len(turn["answer"]) > 68 else ""))
                )
            for ins in bundle.structured_insights[: max(1, 4 - len(feed_items))]:
                feed_items.append((ins.category[:2].upper(), ins.headline[:48], ins.category))

            html_rows = []
            for idx, (abbr, title, sub) in enumerate(feed_items[:4]):
                tone = tones[idx % len(tones)]
                html_rows.append(
                    f"""
                    <div class="do-activity-row">
                        <div class="do-act-badge {tone}">{escape_html(abbr)}</div>
                        <div>
                            <div class="do-act-title">{escape_html(title)}</div>
                            <div class="do-act-sub">{escape_html(sub)}</div>
                        </div>
                    </div>
                    """
                )
            st.markdown("".join(html_rows), unsafe_allow_html=True)

            st.write("")
            fb1, fb2 = st.columns(2)
            if fb1.button("Quality Audit", icon=":material/verified_user:", width="stretch"):
                _go("Data Quality")
            if fb2.button("Clean Data", icon=":material/cleaning_services:", width="stretch"):
                _go("Data Cleaning")

    st.write("")

    # Row 3: Full-Width Dataset Preview & Workspace Actions Card
    with st.container(border=True):
        pt_l, pt_r = st.columns([2, 2])
        with pt_l:
            section_title("Dataset Records Preview", f"Showing first {min(25, len(df))} of {len(df):,} rows")
        with pt_r:
            qa1, qa2, qa3, qa4 = st.columns(4)
            if qa1.button("Explorer", icon=":material/table_view:", width="stretch"):
                _go("Data Explorer")
            if qa2.button("Profiling", icon=":material/query_stats:", width="stretch"):
                _go("Data Profiling")
            if qa3.button("Charts", icon=":material/monitoring:", width="stretch"):
                _go("Visualizations")
            if qa4.button("Reports", type="primary", icon=":material/description:", width="stretch"):
                _go("Reports")

        st.dataframe(df.head(25), width="stretch", height=270)

    result = st.session_state.get("result")
    if result:
        st.write("")
        with st.container(border=True):
            section_title("Latest Multi-Agent Workflow Status")
            done_nodes = {t["node"] for t in (result.get("execution_trace") or [])}
            render_pipeline_diagram(done_nodes)
