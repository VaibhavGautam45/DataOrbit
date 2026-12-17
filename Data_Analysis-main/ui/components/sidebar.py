"""
ui/components/sidebar.py
------------------------
Navigation sidebar with DataOrbit branding, 11-section workspace menu,
active dataset/API status pills, and session reset control.
"""

from __future__ import annotations

import streamlit as st

from agent import agents
from core.validation import escape_html
from ui.state import NAV_SECTIONS, reset_session

NAV_ICONS = {
    "Dashboard": ":material/dashboard:",
    "Data Upload": ":material/upload_file:",
    "Data Explorer": ":material/table_view:",
    "Data Profiling": ":material/query_stats:",
    "Data Quality": ":material/verified_user:",
    "Data Cleaning": ":material/cleaning_services:",
    "AI Analyst": ":material/psychology:",
    "Visualizations": ":material/monitoring:",
    "Reports": ":material/description:",
    "History": ":material/history:",
    "Settings": ":material/settings:",
}


def render_sidebar() -> str:
    """Render the DataOrbit sidebar and return the selected navigation section."""
    with st.sidebar:
        st.markdown(
            """
            <div class="do-brand">
                <div class="do-brand-logo">DO</div>
                <div>
                    <div class="do-brand-name">DataOrbit</div>
                    <div class="do-brand-tag">AI Analytics Platform</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="do-side-label">Workspace</div>', unsafe_allow_html=True)
        selected = st.radio(
            "Navigation",
            NAV_SECTIONS,
            index=NAV_SECTIONS.index(st.session_state.get("nav_page", "Dashboard")),
            format_func=lambda name: f"{name}",
            label_visibility="collapsed",
        )
        st.session_state["nav_page"] = selected

        st.markdown('<div class="do-side-label">Engine Status</div>', unsafe_allow_html=True)
        key_ok = agents.is_api_key_configured()
        model_name = escape_html(agents.get_active_model_name())
        df = st.session_state.get("df")
        file_name = escape_html(st.session_state.get("file_name") or "None")
        ds_label = f"{df.shape[0]:,}x{df.shape[1]}" if df is not None else "None"

        st.markdown(
            f"""
            <div class="do-pill"><span class="led {'ok' if key_ok else 'bad'}"></span>
                <span class="k">Groq API</span><span>{'Connected' if key_ok else 'Key missing'}</span></div>
            <div class="do-pill"><span class="led ok"></span>
                <span class="k">Model</span><span>{model_name}</span></div>
            <div class="do-pill"><span class="led {'ok' if df is not None else 'bad'}"></span>
                <span class="k">Dataset</span><span title="{file_name}">{ds_label}</span></div>
            """,
            unsafe_allow_html=True,
        )
        if df is not None and st.session_state.get("file_name"):
            st.caption(f"Active: `{st.session_state['file_name']}`")
        if not key_ok:
            st.caption("Configure `GROQ_API_KEY` in `.env` or **Settings** for AI features.")

        st.markdown('<div class="do-side-label">Session</div>', unsafe_allow_html=True)
        if st.button("Reset Session", icon=":material/restart_alt:", width="stretch"):
            reset_session()
            st.rerun()

        st.caption("LangChain · LangGraph · Groq · Pandas · Matplotlib")

    return selected

