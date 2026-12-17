"""
ui/pages/upload.py
------------------
Multi-format Data Upload & Sample Dataset page (CSV, TSV, XLSX, XLS, JSON).
Includes preview-before-loading, Excel sheet selection, JSON orientation
selection, file validation metadata, and dataset replacement.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.config import get_config
from core.ingestion import (
    JSON_ORIENTATIONS,
    detect_format,
    get_excel_sheets,
    list_sample_datasets,
    load_dataset,
)
from ui.state import apply_ingestion_result, set_dataset
from ui.theme import section_title

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def render_upload_page() -> None:
    cfg = get_config()
    section_title(
        "Multi-Format Data Upload",
        f"Supported formats: CSV, TSV, XLSX, XLS, JSON (max {cfg.max_upload_mb} MB).",
    )

    tab_upload, tab_sample = st.tabs([":material/upload_file: Upload File", ":material/dataset: Bundled Samples"])

    with tab_upload:
        uploaded = st.file_uploader(
            "Choose a dataset file",
            type=["csv", "tsv", "xlsx", "xls", "json"],
            key=f"page_uploader_{st.session_state['uploader_key']}",
        )

        if uploaded is not None:
            raw_bytes = uploaded.getvalue()
            try:
                fmt = detect_format(uploaded.name, raw_bytes)
            except ValueError as exc:
                st.error(str(exc), icon=":material/error:")
                return

            sheet_name = None
            json_orient = "auto"

            col_opt1, col_opt2 = st.columns(2)
            if fmt in ("xlsx", "xls"):
                try:
                    sheets = get_excel_sheets(raw_bytes, filename=uploaded.name)
                    if sheets:
                        sheet_name = col_opt1.selectbox("Select Excel sheet", sheets)
                except ValueError as exc:
                    st.error(str(exc), icon=":material/error:")
                    return
            elif fmt == "json":
                json_orient = col_opt1.selectbox("JSON orientation", list(JSON_ORIENTATIONS), index=0)

            try:
                preview_res = load_dataset(
                    raw_bytes,
                    filename=uploaded.name,
                    sheet_name=sheet_name,
                    json_orient=json_orient,
                )
            except ValueError as exc:
                st.error(f"Validation failed: {exc}", icon=":material/error:")
                return

            meta = preview_res.metadata
            with st.container(border=True):
                section_title("Pre-Load Validation & Preview", "Inspect structure before activating this dataset.")
                c1, c2, c3, c4, c5 = st.columns(5)
                c1.metric("Filename", meta.filename[:18] + ("..." if len(meta.filename) > 18 else ""))
                c2.metric("Format", meta.file_format)
                c3.metric("File Size", meta.file_size_display)
                c4.metric("Rows", f"{meta.rows:,}")
                c5.metric("Columns", f"{meta.columns:,}")

                for warn in meta.warnings:
                    st.warning(warn, icon=":material/warning:")

                st.dataframe(preview_res.preview.head(20), width="stretch", height=260)

                replace_label = (
                    "Replace Active Dataset & Load"
                    if st.session_state.get("df") is not None
                    else "Load Dataset"
                )
                if st.button(replace_label, type="primary", icon=":material/check_circle:"):
                    apply_ingestion_result(preview_res)
                    st.success(f"Loaded '{meta.filename}' ({meta.rows:,} rows x {meta.columns} cols).")
                    st.rerun()

    with tab_sample:
        samples = list_sample_datasets(DATA_DIR)
        if not samples:
            st.info("No sample datasets found in `data/`.")
        else:
            chosen = st.selectbox("Select sample dataset", samples, format_func=lambda p: p.name)
            if st.button("Load Selected Sample", type="primary", icon=":material/download:"):
                if set_dataset(chosen, chosen.name):
                    st.success(f"Loaded sample '{chosen.name}'.")
                    st.rerun()
                elif st.session_state.get("load_error"):
                    st.error(st.session_state["load_error"])

    # Show active dataset metadata card if loaded
    meta = st.session_state.get("dataset_metadata")
    if meta is not None and st.session_state.get("df") is not None:
        st.write("")
        with st.container(border=True):
            section_title("Active Dataset Metadata")
            df_active = st.session_state["df"]
            d1, d2, d3, d4, d5, d6 = st.columns(6)
            d1.metric("Filename", meta.filename[:18] + ("..." if len(meta.filename) > 18 else ""))
            d2.metric("Format", meta.file_format)
            d3.metric("File Size", meta.file_size_display)
            d4.metric("Current Rows", f"{df_active.shape[0]:,}")
            d5.metric("Current Cols", f"{df_active.shape[1]:,}")
            d6.metric("Status", meta.status)
            extra = []
            if meta.encoding:
                extra.append(f"Encoding: `{meta.encoding}`")
            if meta.sheet_name:
                extra.append(f"Sheet: `{meta.sheet_name}`")
            if meta.json_orient:
                extra.append(f"JSON Orient: `{meta.json_orient}`")
            if extra:
                st.caption(" · ".join(extra))

