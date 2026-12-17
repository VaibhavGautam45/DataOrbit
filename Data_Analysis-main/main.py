"""
main.py
-------
DataOrbit Streamlit application entrypoint.

Handles page configuration, theme injection, session initialization,
sidebar navigation, and dispatching to modular workspace pages under `ui/pages/`.
"""

from __future__ import annotations

import streamlit as st

from ui.components.sidebar import render_sidebar
from ui.pages.analyst import render_analyst_page
from ui.pages.cleaning import render_cleaning_page
from ui.pages.dashboard import render_dashboard_page
from ui.pages.explorer import render_explorer_page
from ui.pages.history import render_history_page
from ui.pages.profiling import render_profiling_page
from ui.pages.quality import render_quality_page
from ui.pages.reports import render_reports_page
from ui.pages.settings import render_settings_page
from ui.pages.upload import render_upload_page
from ui.pages.visualizations import render_visualizations_page
from ui.state import init_session_state
from ui.theme import inject_theme

APP_NAME = "DataOrbit"
APP_TAGLINE = "AI Data Analytics Platform"

st.set_page_config(
    page_title=f"{APP_NAME} · {APP_TAGLINE}",
    page_icon=":material/insights:",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGE_ROUTER = {
    "Dashboard": render_dashboard_page,
    "Data Upload": render_upload_page,
    "Data Explorer": render_explorer_page,
    "Data Profiling": render_profiling_page,
    "Data Quality": render_quality_page,
    "Data Cleaning": render_cleaning_page,
    "AI Analyst": render_analyst_page,
    "Visualizations": render_visualizations_page,
    "Reports": render_reports_page,
    "History": render_history_page,
    "Settings": render_settings_page,
}


def main() -> None:
    """Initialize session state, render sidebar, and dispatch active workspace page."""
    init_session_state()
    inject_theme()
    selected_page = render_sidebar()
    renderer = PAGE_ROUTER.get(selected_page, render_dashboard_page)
    renderer()


if __name__ == "__main__":
    main()
