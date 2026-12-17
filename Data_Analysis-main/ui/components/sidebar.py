"""
ui/components/sidebar.py
------------------------
Reference-driven Sidebar Navigation:
- Branded DataOrbit header (DO mark + AI Analytics Platform subtitle)
- Light/Dark theme switch
- 11 rounded navigation buttons (no radio circles!) with active sage/forest accent
- Compact Engine & Dataset status cards (real provider health + wrapping filenames)
- Visually separated Reset Session control
"""

from __future__ import annotations

import streamlit as st

from agent import agents
from core.validation import escape_html
from ui.state import NAV_SECTIONS, reset_session
from ui.theme import get_theme_mode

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
    """Render the DataOrbit sidebar and return the active navigation section."""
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

        st.markdown('<div class="do-side-label">Theme</div>', unsafe_allow_html=True)
        current_mode = get_theme_mode()
        chosen_theme = st.segmented_control(
            "Theme",
            options=["Light", "Dark"],
            default="Dark" if current_mode == "dark" else "Light",
            label_visibility="collapsed",
            width="stretch",
            key="sidebar_theme_switch",
        )
        if chosen_theme:
            new_mode = chosen_theme.lower()
            if new_mode != current_mode:
                st.session_state["theme_mode"] = new_mode
                st.rerun()

        st.markdown('<div class="do-side-label">Workspace</div>', unsafe_allow_html=True)
        active_page = st.session_state.get("nav_page", "Dashboard")
        if active_page not in NAV_SECTIONS:
            active_page = "Dashboard"

        st.markdown('<div class="do-nav-wrap">', unsafe_allow_html=True)
        for section in NAV_SECTIONS:
            is_active = section == active_page
            if st.button(
                section,
                key=f"nav_btn_{section}",
                icon=NAV_ICONS.get(section, ":material/chevron_right:"),
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                if not is_active:
                    st.session_state["nav_page"] = section
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="do-side-label">Engine Status</div>', unsafe_allow_html=True)
        health = st.session_state.get("provider_health") or agents.check_provider_health(ping_live=False)
        if health.reachable is True:
            api_led = "ok"
            api_text = f"Healthy ({health.latency_ms:.0f}ms)" if health.latency_ms else "Healthy"
        elif not health.configured:
            api_led = "bad"
            api_text = "Offline / deterministic"
        elif health.reachable is False and "Degraded" in health.status_label:
            api_led = "warn"
            api_text = "Degraded"
        elif health.reachable is False:
            api_led = "bad"
            api_text = "Unreachable"
        else:
            api_led = "warn"
            api_text = "Configured"

        model_name = escape_html(agents.get_active_model_name())
        df = st.session_state.get("df")
        file_name = st.session_state.get("file_name") or "None loaded"
        safe_file_name = escape_html(file_name)
        ds_dims = f"{df.shape[0]:,} × {df.shape[1]}" if df is not None else "—"

        st.markdown(
            f"""
            <div class="do-pill"><span class="led {api_led}"></span>
                <span class="k">Groq API</span><span class="v">{escape_html(api_text)}</span></div>
            <div class="do-pill"><span class="led {'ok' if health.configured else 'warn'}"></span>
                <span class="k">Model</span><span class="v">{model_name}</span></div>
            <div class="do-pill"><span class="led {'ok' if df is not None else 'bad'}"></span>
                <span class="k">Dimensions</span><span class="v">{ds_dims}</span></div>
            <div class="do-pill"><span class="led {'ok' if df is not None else 'bad'}"></span>
                <span class="k">Dataset</span><span class="v">{safe_file_name}</span></div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()
        if st.button("Reset Session", icon=":material/restart_alt:", width="stretch"):
            reset_session()
            st.rerun()

        st.caption("DataOrbit v1.0 · Warm Editorial Analytics")

    return st.session_state.get("nav_page", "Dashboard")
