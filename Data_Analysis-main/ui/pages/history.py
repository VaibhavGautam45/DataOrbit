"""
ui/pages/history.py
-------------------
Session-level Analysis History viewer and manager.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from ui.theme import section_title


def render_history_page() -> None:
    section_title(
        "Session Analysis History",
        "View and reopen queries and reports generated during this active browser session.",
    )

    entries: List[Dict[str, Any]] = st.session_state.get("analysis_history") or []
    if not entries:
        st.info("No analyses recorded in this session yet. Ask a question in **AI Analyst** or generate a report in **Reports**.")
        return

    c1, c2 = st.columns([4, 1])
    c1.caption(f"Recorded {len(entries)} session event(s). Raw uploaded rows are not duplicated in history.")
    if c2.button("Clear History", icon=":material/delete:", width="stretch"):
        st.session_state["analysis_history"] = []
        st.rerun()

    summary_df = pd.DataFrame(
        [
            {
                "#": e["id"],
                "Timestamp": e["timestamp"],
                "Dataset": e["dataset_name"],
                "Type": e.get("operation_type", "query"),
                "Question": e["question"][:80],
                "Model": e.get("model_name", "-"),
            }
            for e in reversed(entries)
        ]
    )
    st.dataframe(summary_df, width="stretch", hide_index=True)

    st.write("")
    selected_id = st.selectbox(
        "Inspect saved session entry",
        [e["id"] for e in reversed(entries)],
        format_func=lambda eid: next(
            f"#{e['id']} · {e['dataset_name']} — {e['question'][:60]}"
            for e in entries
            if e["id"] == eid
        ),
    )
    chosen = next((e for e in entries if e["id"] == selected_id), None)
    if chosen:
        with st.container(border=True):
            st.markdown(f"**Dataset:** `{chosen['dataset_name']}` · **Time:** {chosen['timestamp']}")
            st.markdown(f"**Question:** {chosen['question']}")
            st.markdown(chosen["answer"])
            if chosen.get("calculation_method"):
                st.caption(f"Method: {chosen['calculation_method']}")
            if chosen.get("report_markdown"):
                with st.expander("Saved Report Snapshot"):
                    st.markdown(chosen["report_markdown"])
                    st.download_button(
                        "Download Saved Report (.md)",
                        data=chosen["report_markdown"],
                        file_name=f"history_report_{chosen['id']}.md",
                        mime="text/markdown",
                        key=f"dl_hist_{chosen['id']}",
                    )

