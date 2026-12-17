"""Tests for the upgraded 9-agent LangGraph orchestration, fault tolerance, and recovery."""

from __future__ import annotations

import shutil
from unittest.mock import patch

import pandas as pd

from agent.agents import AnalysisPlan
from agent.graph import run_analysis, stream_analysis


def test_langgraph_full_pipeline_success(sample_sales_df: pd.DataFrame) -> None:
    fake_plan = AnalysisPlan(
        intent_summary="Summarize product revenue and distributions.",
        relevant_columns=["Product", "Revenue"],
        groupby_column="Product",
        metric_column="Revenue",
        chart_types=["bar", "histogram"],
        needs_grouped_summary=True,
        needs_statistics=True,
        needs_visualization=True,
        needs_query=False,
    )

    with (
        patch("agent.agents.run_planner_agent", return_value=fake_plan),
        patch("agent.agents.get_llm", side_effect=RuntimeError("mocked offline")),
    ):
        final_state = run_analysis(
            sample_sales_df,
            "Summarize this dataset.",
            dataset_name="sample_sales.csv",
            include_query=False,
        )

    try:
        assert final_state["statistics"]["row_count"] == 6
        assert len(final_state["charts"]) == 2
        assert final_state["quality_report"].quality_score > 0
        assert final_state["validation_report"]["checks"]
        assert "## 1. Executive Summary" in final_state["report"]
        assert "## 11. Conclusion" in final_state["report"]
        nodes_ran = {t["node"] for t in final_state["execution_trace"]}
        assert {
            "data_understanding",
            "planner",
            "data_quality",
            "statistics",
            "visualization",
            "insight",
            "validation",
            "report",
        }.issubset(nodes_ran)
    finally:
        shutil.rmtree(final_state["chart_dir"], ignore_errors=True)


def test_langgraph_recovers_from_planner_timeout_and_invalid_output(sample_sales_df: pd.DataFrame) -> None:
    with (
        patch("agent.agents.run_planner_agent", side_effect=TimeoutError("Groq timeout")),
        patch("agent.agents.get_llm", side_effect=ValueError("invalid structured JSON")),
    ):
        yielded_nodes = []
        last_state = None
        for node_name, state in stream_analysis(
            sample_sales_df,
            "What drives revenue?",
            dataset_name="sample_sales.csv",
        ):
            yielded_nodes.append(node_name)
            last_state = state

    try:
        assert last_state is not None
        assert "planner" in yielded_nodes
        assert "report" in yielded_nodes
        assert any("Planner fallback" in err for err in last_state.get("node_errors", []))
        assert last_state["report"]
    finally:
        if last_state and last_state.get("chart_dir"):
            shutil.rmtree(last_state["chart_dir"], ignore_errors=True)

