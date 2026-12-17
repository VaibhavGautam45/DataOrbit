"""
ui/pages/settings.py
--------------------
Runtime Settings, Model Configuration, Environment Limits, and Observability Logs.
"""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from agent import agents
from core.config import AVAILABLE_GROQ_MODELS, get_config
from core.logging_utils import clear_log_buffer, get_recent_logs
from ui.state import cleanup_temp_dir
from ui.theme import section_title


def render_settings_page() -> None:
    cfg = get_config()
    section_title(
        "Platform Settings & Observability",
        "Configure runtime Groq model options, inspect system limits, and view redacted diagnostic logs.",
    )

    with st.container(border=True):
        section_title("LLM & Groq Configuration")
        model_options = list(AVAILABLE_GROQ_MODELS)
        if cfg.groq_model_name not in model_options:
            model_options.insert(0, cfg.groq_model_name)

        chosen_model = st.selectbox(
            "Active Groq Model",
            model_options,
            index=model_options.index(cfg.groq_model_name),
            help="Updates GROQ_MODEL_NAME for the current running process.",
        )

        session_key = st.text_input(
            "Optional Session Groq API Key (in-memory only, never saved to disk)",
            type="password",
            placeholder="gsk_... (leave blank to use .env)",
        )

        c_apply, c_ping = st.columns([1, 1])
        if c_apply.button("Apply Runtime Settings", type="primary", icon=":material/save:", width="stretch"):
            os.environ["GROQ_MODEL_NAME"] = chosen_model
            agents.GROQ_MODEL_NAME = chosen_model
            if session_key.strip():
                os.environ["GROQ_API_KEY"] = session_key.strip()
            st.session_state["provider_health"] = agents.check_provider_health(ping_live=False)
            st.success(f"Active model set to `{chosen_model}` for this session.")
            st.rerun()

        if c_ping.button("Verify Provider Connection", icon=":material/network_check:", width="stretch"):
            with st.spinner("Testing Groq provider connectivity..."):
                health = agents.check_provider_health(ping_live=True)
                st.session_state["provider_health"] = health
                if health.reachable:
                    st.success(f"{health.provider} ({health.model}): {health.status_label}")
                else:
                    st.warning(f"{health.provider}: {health.status_label} — {health.error or ''}")

        st.caption(
            f"API Key Status: **{'Configured' if agents.is_api_key_configured() else 'Missing'}** · "
            f"Timeout: **{cfg.llm_timeout_seconds}s** · Max Retries: **{cfg.llm_max_retries}**"
        )

    st.write("")
    with st.container(border=True):
        section_title("Security & Resource Limits")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Max Upload Size", f"{cfg.max_upload_mb} MB")
        c2.metric("Max Result Rows", f"{cfg.max_result_rows}")
        c3.metric("Query Execution", "Zero-Eval Schema")
        c4.metric("Log Level", cfg.log_level)

        if st.button("Clean Temporary Chart Files", icon=":material/cleaning_services:"):
            cleanup_temp_dir("last_chart_dir")
            cleanup_temp_dir("studio_chart_dir")
            st.success("Temporary chart directories cleaned.")

    st.write("")
    with st.container(border=True):
        section_title("Structured Diagnostic Logs (Secret-Redacted)")
        c_log1, c_log2 = st.columns([4, 1])
        c_log1.caption("All API keys, tokens, and credentials are automatically masked.")
        if c_log2.button("Clear Logs", icon=":material/delete_sweep:", width="stretch"):
            clear_log_buffer()
            st.rerun()

        logs = get_recent_logs(100)
        if not logs:
            st.info("No log events recorded yet.")
        else:
            st.dataframe(pd.DataFrame(list(reversed(logs))), width="stretch", hide_index=True)

