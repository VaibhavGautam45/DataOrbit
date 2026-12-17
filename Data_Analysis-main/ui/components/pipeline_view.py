"""
ui/components/pipeline_view.py
------------------------------
Visualizes the 9-agent LangGraph pipeline and node execution observability trace.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

PIPELINE_STEPS = {
    "data_understanding": ("Data Understanding", "profiled schema, column roles, and time axes"),
    "planner": ("Planner", "turned the question into a structured analysis plan"),
    "data_quality": ("Data Quality", "audited completeness, duplicates, types, and outliers"),
    "statistics": ("Statistics", "computed exact summaries and group-bys"),
    "query": ("Query", "executed zero-eval analytical query"),
    "visualization": ("Visualization", "rendered question-relevant charts"),
    "insight": ("Insights", "synthesized numerically grounded findings"),
    "validation": ("Validation", "verified computed outputs and consistency"),
    "report": ("Report", "assembled the 11-section executive report"),
}


def render_pipeline_diagram(completed_nodes: set[str] | None = None) -> None:
    """Render the conditional + parallel LangGraph pipeline status diagram."""
    done_set = completed_nodes or set()

    def node(key: str, label: str | None = None) -> str:
        cls = "do-pipe-node done" if key in done_set else "do-pipe-node"
        text = label or PIPELINE_STEPS[key][0]
        return f'<div class="{cls}"><span class="dot"></span>{text}</div>'

    arrow = '<span class="do-pipe-arrow">&rarr;</span>'
    st.markdown(
        f"""
        <div class="do-pipeline">
            {node("data_understanding", "Understanding")}{arrow}
            {node("planner")}{arrow}
            {node("data_quality", "Quality")}{arrow}
            <div class="do-pipe-col">
                {node("statistics")}
                {node("query")}
                {node("visualization")}
            </div>{arrow}
            {node("insight")}{arrow}
            {node("validation")}{arrow}
            {node("report")}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_execution_trace(trace: List[Dict[str, Any]]) -> None:
    """Render node timing and status observability table."""
    if not trace:
        return
    with st.expander("Workflow Observability & Node Trace", icon=":material/monitoring:"):
        df_trace = pd.DataFrame(trace)
        st.dataframe(df_trace, width="stretch", hide_index=True)

