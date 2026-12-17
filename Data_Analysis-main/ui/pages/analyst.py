"""
ui/pages/analyst.py
-------------------
Conversational AI Analyst & Multi-Agent LangGraph Workflow page.
Supports session-level follow-up questions, grounded query results + tables,
parallel 9-agent pipeline execution with live progress, statistics, charts,
insights, validation, and report preview.
"""

from __future__ import annotations

import time
from typing import Any, Dict

import pandas as pd
import streamlit as st

from agent import agents
from agent.graph import stream_analysis
from core.reporting import dataframe_to_csv_bytes
from ui.components.pipeline_view import (
    PIPELINE_STEPS,
    render_execution_trace,
    render_pipeline_diagram,
)
from ui.state import clear_conversation, clear_overview, record_session_history
from ui.theme import get_theme_mode, section_title

EXAMPLE_QUESTIONS = [
    "Summarize this dataset.",
    "Generate business insights.",
    "Which product generated the highest revenue?",
    "Show monthly revenue growth.",
    "What are the top 5 products?",
    "Find the strongest correlations.",
    "Are there any missing values?",
    "Compare revenue across cities.",
]


def _on_suggestion() -> None:
    choice = st.session_state.get("suggestion_pill")
    if choice:
        st.session_state["question_input"] = choice
    st.session_state["suggestion_pill"] = None


def _clear_question_input() -> None:
    st.session_state["question_input"] = ""


def _run_ai_workflow(question: str, *, full: bool) -> None:
    df: pd.DataFrame = st.session_state["df"]
    dataset_name = st.session_state.get("file_name") or "Active Dataset"
    started = time.perf_counter()

    with st.status("Running DataOrbit workflow...", expanded=True) as status:
        try:
            st.write(":material/forum: **Query Agent** — executing schema-validated Pandas query")
            q_res = agents.run_query_agent(
                question,
                df,
                conversation_history=st.session_state.get("history"),
                return_full=True,
            )
            turn = {
                "question": question,
                "answer": q_res.answer,
                "calculation_method": q_res.calculation_method,
                "relevant_columns": q_res.relevant_columns,
                "limitations": q_res.limitations,
                "result_table": q_res.result_table,
                "operation_type": q_res.operation_type,
            }
            st.session_state["history"].append(turn)

            report_md = ""
            if full:
                clear_overview()
                final_state = None
                for node_name, state in stream_analysis(
                    df,
                    question,
                    dataset_name=dataset_name,
                    include_query=False,
                    conversation_history=st.session_state.get("history"),
                    theme=get_theme_mode(),
                ):
                    st.session_state["last_chart_dir"] = state.get("chart_dir")
                    label, desc = PIPELINE_STEPS.get(node_name, (node_name.title(), "completed"))
                    st.write(f":material/check_circle: **{label}** — {desc}")
                    final_state = state
                st.session_state["result"] = final_state
                if final_state:
                    report_md = final_state.get("report") or ""

            record_session_history(
                question=question,
                answer=q_res.answer,
                operation_type=q_res.operation_type,
                calculation_method=q_res.calculation_method,
                report_markdown=report_md,
                model_name=agents.get_active_model_name(),
            )

            elapsed = time.perf_counter() - started
            status.update(label=f"Workflow completed in {elapsed:.1f}s", state="complete", expanded=False)
        except Exception as exc:  # noqa: BLE001
            status.update(label="Workflow encountered an error", state="error", expanded=True)
            st.error(f"Analysis failed: {exc}", icon=":material/error:")


def _render_statistics_tab(stats: Dict[str, Any]) -> None:
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows", f"{stats.get('row_count', 0):,}")
    c2.metric("Columns", f"{stats.get('column_count', 0):,}")
    missing = stats.get("missing_values") or {}
    c3.metric("Columns with Missing Values", len(missing))

    left, right = st.columns(2)
    with left:
        st.markdown("**Missing Values**")
        if missing:
            st.dataframe(pd.DataFrame(list(missing.items()), columns=["Column", "Missing"]), width="stretch", hide_index=True)
        else:
            st.success("No missing values.", icon=":material/check_circle:")
    with right:
        unique_counts = stats.get("categorical_unique_counts") or {}
        if unique_counts:
            st.markdown("**Distinct Values per Categorical Column**")
            st.dataframe(pd.DataFrame(list(unique_counts.items()), columns=["Column", "Distinct Values"]), width="stretch", hide_index=True)

    num_summary = stats.get("numeric_summary") or {}
    if num_summary:
        st.markdown("**Numeric Summary**")
        st.dataframe(pd.DataFrame(num_summary).T, width="stretch")

    grouped = stats.get("grouped_summary")
    if grouped and grouped.get("data"):
        st.markdown(f"**Grouped Summary: {grouped['metric_column']} by {grouped['groupby_column']}**")
        st.dataframe(pd.DataFrame(grouped["data"]).T, width="stretch")


def render_analyst_page() -> None:
    df: pd.DataFrame | None = st.session_state.get("df")
    if df is None:
        st.info("Load a dataset in **Data Upload** or **Dashboard** first.")
        return

    section_title(
        "AI Analyst & Conversational Query Studio",
        "Ask questions or follow-ups in plain English. All numbers come from verified Pandas operations (zero eval).",
    )

    with st.container(border=True):
        st.pills(
            "Example questions",
            EXAMPLE_QUESTIONS,
            selection_mode="single",
            key="suggestion_pill",
            on_change=_on_suggestion,
            label_visibility="collapsed",
        )
        question = st.text_area(
            "Question",
            key="question_input",
            placeholder="e.g. Which region has the highest sales? Follow up with: Compare its monthly performance.",
            height=90,
            label_visibility="collapsed",
        )

        c1, c2, c3, c4 = st.columns([2, 2, 1.2, 1.2])
        ask_clicked = c1.button("Ask Question", type="primary", icon=":material/send:", width="stretch")
        full_clicked = c2.button("Run Full 9-Agent Pipeline", icon=":material/hub:", width="stretch")
        c3.button(
            "Clear Conversation",
            icon=":material/chat_bubble_outline:",
            width="stretch",
            on_click=clear_conversation,
        )
        c4.button(
            "Clear Input",
            icon=":material/backspace:",
            width="stretch",
            on_click=_clear_question_input,
        )

    if ask_clicked or full_clicked:
        clean_q = question.strip()
        if not clean_q and full_clicked and st.session_state["history"]:
            clean_q = st.session_state["history"][-1]["question"]
        if not clean_q:
            st.warning("Type a question first.", icon=":material/edit:")
        elif not agents.is_api_key_configured():
            st.error("GROQ_API_KEY is missing. Add it in `.env` or **Settings**.", icon=":material/key:")
        else:
            run_full = full_clicked or st.session_state.get("result") is None
            _run_ai_workflow(clean_q, full=run_full)

    history = st.session_state.get("history") or []
    result = st.session_state.get("result")
    if not history and not result:
        return

    st.write("")
    if result:
        done_nodes = {t["node"] for t in (result.get("execution_trace") or [])}
        render_pipeline_diagram(done_nodes)
        render_execution_trace(result.get("execution_trace") or [])
        if result.get("error"):
            st.warning(f"Partial pipeline warning: {result['error']}", icon=":material/warning:")

    t_conv, t_stats, t_charts, t_insights, t_val = st.tabs(
        [
            ":material/forum: Conversation & Result",
            ":material/bar_chart: Statistics",
            ":material/monitoring: Charts",
            ":material/lightbulb: Grounded Insights",
            ":material/fact_check: Validation",
        ]
    )

    with t_conv:
        if not history:
            st.info("Ask a question to start a session conversation.")
        else:
            for idx, turn in enumerate(reversed(history)):
                is_latest = idx == 0
                with st.container(border=True):
                    st.markdown(f"**Q:** {turn['question']}")
                    st.markdown(turn["answer"])
                    st.caption(
                        f"Method: {turn.get('calculation_method', '-')} · "
                        f"Columns: {', '.join(turn.get('relevant_columns') or []) or 'N/A'}"
                    )
                    if turn.get("limitations"):
                        st.info(f"Limitation: {turn['limitations']}", icon=":material/info:")
                    tbl = turn.get("result_table")
                    if isinstance(tbl, pd.DataFrame) and not tbl.empty:
                        with st.expander("Computed Result Table", expanded=is_latest):
                            st.dataframe(tbl, width="stretch", hide_index=True)
                            st.download_button(
                                "Download Result CSV",
                                data=dataframe_to_csv_bytes(tbl),
                                file_name=f"query_result_{len(history) - idx}.csv",
                                mime="text/csv",
                                key=f"dl_q_{len(history) - idx}",
                            )

    if not result:
        for t in (t_stats, t_charts, t_insights, t_val):
            with t:
                st.info("Click **Run Full 9-Agent Pipeline** to populate this section.")
        return

    with t_stats:
        _render_statistics_tab(result.get("statistics") or {})

    with t_charts:
        charts = result.get("charts") or []
        if not charts:
            st.info("No charts generated for this query.")
        cols = st.columns(2)
        for i, ch in enumerate(charts):
            with cols[i % 2].container(border=True):
                st.markdown(f"**{ch['title']}**")
                st.image(ch["path"], width="stretch")

    with t_insights:
        bundle = result.get("insights_bundle")
        if bundle and getattr(bundle, "structured_insights", None):
            with st.container(border=True):
                section_title("Deterministic Evidence & Findings", "Computed directly from dataset values.")
                for ins in bundle.structured_insights:
                    st.markdown(f"- **{ins.headline}** (`{ins.category}`): {ins.fact_statement}")
            if getattr(bundle, "recommendations", None):
                with st.container(border=True):
                    section_title("Recommendations", "Actionable next steps grounded in observed patterns.")
                    for rec in bundle.recommendations:
                        st.markdown(f"- {rec}")
            if getattr(bundle, "limitations", None):
                with st.container(border=True):
                    section_title("Limitations & Scope")
                    for lim in bundle.limitations:
                        st.markdown(f"- {lim}")
        with st.container(border=True):
            section_title("AI-Generated Interpretation", "Natural-language synthesis grounded in computed statistics.")
            st.markdown(result.get("insights") or "No insights generated.")

    with t_val:
        val_rep = result.get("validation_report") or {}
        checks = val_rep.get("checks") or []
        if checks:
            st.dataframe(pd.DataFrame(checks), width="stretch", hide_index=True)
        for w in val_rep.get("warnings") or []:
            st.warning(w, icon=":material/warning:")

