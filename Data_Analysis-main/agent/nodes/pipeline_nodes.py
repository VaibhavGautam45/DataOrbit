"""
agent/nodes/pipeline_nodes.py
-----------------------------
Specialized LangGraph nodes with timing observability and error isolation:
1. data_understanding_node
2. planner_node
3. data_quality_node
4. statistics_node
5. query_node
6. visualization_node
7. insight_node
8. validation_node
9. report_node
"""

from __future__ import annotations

import time
from typing import Any, Dict, List

from agent import agents
from agent.state import AgentState
from core.data_quality import assess_data_quality
from core.insights import generate_grounded_ai_insights
from core.logging_utils import log_event
from core.profiling import profile_dataset
from core.query_engine import QueryResult, run_secure_query
from core.reporting import build_report_payload, generate_markdown_report


def _trace(node: str, status: str, started: float, detail: str = "") -> List[Dict[str, Any]]:
    duration_ms = round((time.perf_counter() - started) * 1000.0, 1)
    log_event("agent_node_complete", node=node, status=status, duration_ms=duration_ms, detail=detail)
    return [{"node": node, "status": status, "duration_ms": duration_ms, "detail": detail}]


def data_understanding_node(state: AgentState) -> Dict[str, Any]:
    """Profile the dataset and extract semantic roles (metrics, dimensions, time axes)."""
    t0 = time.perf_counter()
    df = state["dataframe"]
    prof = state.get("profile") or profile_dataset(df)
    understanding = agents.run_data_understanding_agent(df, profile=prof)
    return {
        "profile": prof,
        "data_understanding": understanding,
        "execution_trace": _trace(
            "data_understanding",
            "ok",
            t0,
            f"{prof.total_rows:,} rows, {prof.total_columns} cols",
        ),
    }


def planner_node(state: AgentState) -> Dict[str, Any]:
    """Turn the user's question into a validated AnalysisPlan (with deterministic fallback)."""
    t0 = time.perf_counter()
    df = state["dataframe"]
    question = state["user_question"]
    try:
        plan = agents.run_planner_agent(question, df)
        status = "ok"
        detail = plan.intent_summary
        errors: List[str] = []
    except Exception as exc:  # noqa: BLE001
        plan = agents.fallback_analysis_plan(question, df)
        status = "fallback"
        detail = f"Fallback plan used ({exc})"
        errors = [f"Planner fallback: {exc}"]

    if state.get("include_query") is False:
        plan.needs_query = False
    if state.get("full_pipeline") is True:
        plan.needs_statistics = True

    out: Dict[str, Any] = {
        "plan": plan,
        "execution_trace": _trace("planner", status, t0, detail),
    }
    if errors:
        out["node_errors"] = errors
    return out


def data_quality_node(state: AgentState) -> Dict[str, Any]:
    """Run deterministic Data Quality checks without mutating the dataset."""
    t0 = time.perf_counter()
    df = state["dataframe"]
    prof = state.get("profile")
    quality = state.get("quality_report") or assess_data_quality(df, profile=prof)
    return {
        "quality_report": quality,
        "execution_trace": _trace(
            "data_quality",
            "ok",
            t0,
            f"Score {quality.quality_score}/100 ({len(quality.confirmed_issues)} confirmed)",
        ),
    }


def route_analysis_branches(state: AgentState) -> List[str]:
    """
    Conditionally fan-out to analysis branches based on the Planner's output.
    Always runs at least statistics if no branch was requested.
    """
    plan = state.get("plan")
    branches: List[str] = []
    if plan is None:
        return ["statistics", "visualization"]
    if getattr(plan, "needs_statistics", True):
        branches.append("statistics")
    if getattr(plan, "needs_query", False) and state.get("include_query", True):
        branches.append("query")
    if getattr(plan, "needs_visualization", True) and state.get("chart_dir"):
        branches.append("visualization")
    if not branches:
        branches.append("statistics")
    return branches


def statistics_node(state: AgentState) -> Dict[str, Any]:
    """Compute exact Pandas statistics (runs in parallel with query & visualization)."""
    t0 = time.perf_counter()
    try:
        stats = agents.compute_statistics(state["dataframe"], state["plan"])
        return {
            "statistics": stats,
            "execution_trace": _trace("statistics", "ok", t0, f"{stats.get('row_count', 0):,} rows"),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "statistics": {"row_count": int(state["dataframe"].shape[0]), "column_count": int(state["dataframe"].shape[1])},
            "node_errors": [f"Statistics error: {exc}"],
            "execution_trace": _trace("statistics", "error", t0, str(exc)),
        }


def query_node(state: AgentState) -> Dict[str, Any]:
    """Execute zero-eval constrained analytical query (runs in parallel)."""
    t0 = time.perf_counter()
    try:
        q_res: QueryResult = run_secure_query(
            state["user_question"],
            state["dataframe"],
            conversation_history=state.get("conversation_history"),
        )
        return {
            "query_result": q_res,
            "execution_trace": _trace("query", "ok" if q_res.success else "warn", t0, q_res.operation_type),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "query_result": None,
            "node_errors": [f"Query node error: {exc}"],
            "execution_trace": _trace("query", "error", t0, str(exc)),
        }


def visualization_node(state: AgentState) -> Dict[str, Any]:
    """Render relevant charts (runs in parallel with statistics & query)."""
    t0 = time.perf_counter()
    try:
        charts = agents.create_charts(
            state["dataframe"],
            state["plan"],
            state["chart_dir"],
            profile=state.get("profile"),
            theme=state.get("theme", "light"),
        )
        return {
            "charts": charts,
            "execution_trace": _trace("visualization", "ok", t0, f"{len(charts)} chart(s)"),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "charts": [],
            "node_errors": [f"Visualization error: {exc}"],
            "execution_trace": _trace("visualization", "error", t0, str(exc)),
        }


def insight_node(state: AgentState) -> Dict[str, Any]:
    """Synthesize grounded insights from statistics, profile, and quality report."""
    t0 = time.perf_counter()
    stats = state.get("statistics") or {}
    try:
        llm = None
        try:
            llm = agents.get_llm(temperature=0.35)
        except Exception:  # noqa: BLE001
            llm = None
        bundle = generate_grounded_ai_insights(
            state["user_question"],
            state["dataframe"],
            stats,
            profile=state.get("profile"),
            quality=state.get("quality_report"),
            llm=llm,
        )
        text = bundle.ai_narrative or bundle.markdown_summary
        status = "ok" if llm is not None else "fallback"
        return {
            "insights_bundle": bundle,
            "insights": text,
            "execution_trace": _trace("insight", status, t0, f"{len(bundle.structured_insights)} grounded findings"),
        }
    except Exception as exc:  # noqa: BLE001
        fallback = f"_AI insights unavailable: {exc}_"
        return {
            "insights": fallback,
            "error": str(exc),
            "node_errors": [f"Insight error: {exc}"],
            "execution_trace": _trace("insight", "error", t0, str(exc)),
        }


def validation_node(state: AgentState) -> Dict[str, Any]:
    """Verify computed statistics, chart paths, query outputs, and grounded insights."""
    t0 = time.perf_counter()
    report = agents.run_validation_agent(
        statistics=state.get("statistics"),
        charts=state.get("charts"),
        insights=state.get("insights", ""),
        query_result=state.get("query_result"),
    )
    return {
        "validation_report": report,
        "execution_trace": _trace(
            "validation",
            "ok" if report["passed"] else "warn",
            t0,
            f"{len(report['checks'])} checks",
        ),
    }


def report_node(state: AgentState) -> Dict[str, Any]:
    """Assemble the final 11-section report payload and Markdown text."""
    t0 = time.perf_counter()
    stats = state.get("statistics") or {}
    charts = state.get("charts") or []
    insights = state.get("insights") or ""
    dataset_name = state.get("dataset_name") or "Active Dataset"
    question = state["user_question"]

    executive_summary = ""
    err_msg: str | None = state.get("error")
    try:
        llm = agents.get_llm(temperature=0.3)
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        from core.validation import sanitize_prompt_text

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", agents.REPORT_SYSTEM_PROMPT),
                ("human", "User question: {question}\n\nInsights:\n{insights}"),
            ]
        )
        chain = prompt | llm | StrOutputParser()
        executive_summary = agents.invoke_with_retry(
            lambda: chain.invoke(
                {
                    "question": sanitize_prompt_text(question, 400),
                    "insights": sanitize_prompt_text(insights, 2000),
                }
            ),
            operation_name="report_executive_summary",
        )
        status = "ok"
    except Exception as exc:  # noqa: BLE001
        status = "fallback"
        err_msg = err_msg or str(exc)
        executive_summary = (
            f"This report analyzes '{dataset_name}' ({stats.get('row_count', '-')} rows, "
            f"{stats.get('column_count', '-')} columns) in response to: \"{question}\". "
            "All numerical summaries and findings below were derived deterministically from the active dataset."
        )

    payload = build_report_payload(
        question=question,
        dataset_name=dataset_name,
        executive_summary=executive_summary,
        statistics=stats,
        charts=charts,
        insights_text=insights,
        profile=state.get("profile"),
        quality=state.get("quality_report"),
        insights_bundle=state.get("insights_bundle"),
        model_name=agents.get_active_model_name(),
    )
    markdown = generate_markdown_report(payload)

    out: Dict[str, Any] = {
        "report_payload": payload,
        "report": markdown,
        "execution_trace": _trace("report", status, t0, f"{len(markdown)} chars"),
    }
    if err_msg:
        out["error"] = err_msg
    return out

