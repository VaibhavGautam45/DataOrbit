"""
ui/state.py
-----------
Session state management, dataset lifecycle, cleaning manager integration,
conversational history, session-level analysis history, and temp cleanup.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from core.cleaning import CleaningManager
from core.data_quality import DataQualityReport, assess_data_quality
from core.ingestion import DatasetMetadata, IngestionResult, load_dataset
from core.logging_utils import log_event
from core.profiling import DatasetProfile, profile_dataset

NAV_SECTIONS = [
    "Dashboard",
    "Data Upload",
    "Data Explorer",
    "Data Profiling",
    "Data Quality",
    "Data Cleaning",
    "AI Analyst",
    "Visualizations",
    "Reports",
    "History",
    "Settings",
]

MAX_HISTORY_ITEMS = 40


def prune_stale_temp_dirs(max_age_seconds: int = 21600) -> int:
    """Remove stale DataOrbit temporary chart directories older than max_age_seconds."""
    removed = 0
    tmp_root = Path(tempfile.gettempdir())
    now = time.time()
    for prefix in ("dataorbit_charts_", "dataorbit_studio_", "ai_data_analyst_charts_"):
        for candidate in tmp_root.glob(f"{prefix}*"):
            if not candidate.is_dir():
                continue
            try:
                if now - candidate.stat().st_mtime > max_age_seconds:
                    shutil.rmtree(candidate, ignore_errors=True)
                    removed += 1
            except OSError:
                continue
    return removed


def init_session_state() -> None:
    """Initialize all required Streamlit session state keys safely across reruns."""
    defaults: Dict[str, Any] = {
        "nav_page": "Dashboard",
        "theme_mode": "dark",  # Matches the dark emerald liquid-glass UI
        "provider_health": None,
        "df": None,
        "dataset_version": 0,
        "file_name": None,
        "dataset_metadata": None,
        "profile_cache": None,
        "profile_cache_version": -1,
        "quality_cache": None,
        "quality_cache_version": -1,
        "cleaning_manager": None,
        "cleaning_preview": None,
        "result": None,  # Latest full LangGraph AgentState
        "last_chart_dir": None,
        "studio_chart_dir": None,
        "studio_charts": [],
        "dashboard_chart_cache": None,
        "history": [],  # Active dataset conversational Q&A turns
        "analysis_history": [],  # Session-level cross-dataset history
        "load_error": None,
        "uploader_key": 0,
        "question_input": "",
        "runtime_model": None,
        "temp_pruned": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val
    if not st.session_state["temp_pruned"]:
        prune_stale_temp_dirs()
        st.session_state["temp_pruned"] = True


def cleanup_temp_dir(key: str) -> None:
    """Safely remove a temporary chart directory stored in session_state."""
    path = st.session_state.get(key)
    if path:
        shutil.rmtree(path, ignore_errors=True)
    st.session_state[key] = None


def clear_overview() -> None:
    """Drop the full LangGraph pipeline result and its temp chart files."""
    cleanup_temp_dir("last_chart_dir")
    st.session_state["result"] = None


def clear_conversation() -> None:
    """Clear only the current conversation history without removing the active dataset."""
    st.session_state["history"] = []
    st.session_state["question_input"] = ""


def clear_results() -> None:
    """Clear pipeline overview, studio charts, and active conversation."""
    clear_overview()
    cleanup_temp_dir("studio_chart_dir")
    st.session_state["studio_charts"] = []
    st.session_state["dashboard_chart_cache"] = None
    clear_conversation()


def reset_session() -> None:
    """Clear loaded dataset, cleaning state, conversation, and temporary files."""
    clear_results()
    st.session_state["df"] = None
    st.session_state["file_name"] = None
    st.session_state["dataset_metadata"] = None
    st.session_state["profile_cache"] = None
    st.session_state["profile_cache_version"] = -1
    st.session_state["quality_cache"] = None
    st.session_state["quality_cache_version"] = -1
    st.session_state["cleaning_manager"] = None
    st.session_state["cleaning_preview"] = None
    st.session_state["load_error"] = None
    st.session_state["question_input"] = ""
    st.session_state["uploader_key"] += 1


def apply_ingestion_result(res: IngestionResult) -> None:
    """Install a newly ingested dataset into session state, resetting per-dataset state."""
    clear_results()
    st.session_state["df"] = res.df
    st.session_state["dataset_version"] += 1
    st.session_state["file_name"] = res.metadata.filename
    st.session_state["dataset_metadata"] = res.metadata
    st.session_state["cleaning_manager"] = CleaningManager(res.df)
    st.session_state["cleaning_preview"] = None
    st.session_state["profile_cache"] = None
    st.session_state["profile_cache_version"] = -1
    st.session_state["quality_cache"] = None
    st.session_state["quality_cache_version"] = -1
    st.session_state["load_error"] = None


def set_dataset(
    source: Any,
    name: str,
    *,
    sheet_name: Optional[str] = None,
    json_orient: str = "auto",
) -> bool:
    """Load and validate a dataset into session state. Returns True on success."""
    try:
        res = load_dataset(source, filename=name, sheet_name=sheet_name, json_orient=json_orient)
    except ValueError as exc:
        st.session_state["load_error"] = str(exc)
        log_event("dataset_load_error", level="WARNING", filename=name, error=str(exc))
        return False

    apply_ingestion_result(res)
    return True


def sync_cleaned_dataframe(new_df: pd.DataFrame) -> None:
    """Update active DataFrame after a cleaning operation/undo/reset and invalidate caches."""
    st.session_state["df"] = new_df
    st.session_state["dataset_version"] += 1
    st.session_state["profile_cache"] = None
    st.session_state["profile_cache_version"] = -1
    st.session_state["quality_cache"] = None
    st.session_state["quality_cache_version"] = -1
    st.session_state["cleaning_preview"] = None


def get_active_profile() -> Optional[DatasetProfile]:
    """Return cached DatasetProfile for the current dataset version."""
    df = st.session_state.get("df")
    if df is None:
        return None
    ver = st.session_state["dataset_version"]
    if st.session_state.get("profile_cache") is None or st.session_state.get("profile_cache_version") != ver:
        st.session_state["profile_cache"] = profile_dataset(df)
        st.session_state["profile_cache_version"] = ver
    return st.session_state["profile_cache"]


def get_active_quality() -> Optional[DataQualityReport]:
    """Return cached DataQualityReport for the current dataset version."""
    df = st.session_state.get("df")
    if df is None:
        return None
    ver = st.session_state["dataset_version"]
    if st.session_state.get("quality_cache") is None or st.session_state.get("quality_cache_version") != ver:
        prof = get_active_profile()
        st.session_state["quality_cache"] = assess_data_quality(df, profile=prof)
        st.session_state["quality_cache_version"] = ver
    return st.session_state["quality_cache"]


def get_studio_chart_dir() -> str:
    """Return or create a managed temp directory for manual Visualizations Studio charts."""
    d = st.session_state.get("studio_chart_dir")
    if not d or not Path(d).exists():
        d = tempfile.mkdtemp(prefix="dataorbit_studio_")
        st.session_state["studio_chart_dir"] = d
    return d


def record_session_history(
    *,
    question: str,
    answer: str,
    operation_type: str = "query",
    calculation_method: str = "",
    report_markdown: str = "",
    model_name: str = "",
) -> None:
    """Append an analysis entry to session-level history (no raw dataset rows stored)."""
    entry = {
        "id": len(st.session_state["analysis_history"]) + 1,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "dataset_name": st.session_state.get("file_name") or "Unknown",
        "question": question,
        "answer": answer,
        "operation_type": operation_type,
        "calculation_method": calculation_method,
        "report_markdown": report_markdown,
        "model_name": model_name,
    }
    history: List[Dict[str, Any]] = st.session_state["analysis_history"]
    history.append(entry)
    if len(history) > MAX_HISTORY_ITEMS:
        del history[0 : len(history) - MAX_HISTORY_ITEMS]

