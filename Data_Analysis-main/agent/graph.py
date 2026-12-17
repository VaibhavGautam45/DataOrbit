"""
agent/graph.py
--------------
LangGraph orchestration for DataOrbit's 9-agent analytics pipeline:

    START
      |
      v
    data_understanding
      |
      v
    planner
      |
      v
    data_quality
      |
    (conditional fan-out)
     /       |       \\
    v        v        v
 statistics query visualization   (parallel branches)
     \\       |       /
      v      v      v
        insight
           |
           v
       validation
           |
           v
         report
           |
           v
          END
"""

from __future__ import annotations

import tempfile
from typing import Any, Dict, Iterator, List, Optional, Tuple

import pandas as pd
from langgraph.graph import END, START, StateGraph

from agent.nodes.pipeline_nodes import (
    data_quality_node,
    data_understanding_node,
    insight_node,
    planner_node,
    query_node,
    report_node,
    route_analysis_branches,
    statistics_node,
    validation_node,
    visualization_node,
)
from agent.state import AgentState


def build_graph():
    """Build and compile the DataOrbit LangGraph state graph."""
    graph = StateGraph(AgentState)

    graph.add_node("data_understanding", data_understanding_node)
    graph.add_node("planner", planner_node)
    graph.add_node("data_quality", data_quality_node)
    graph.add_node("statistics", statistics_node)
    graph.add_node("query", query_node)
    graph.add_node("visualization", visualization_node)
    graph.add_node("insight", insight_node)
    graph.add_node("validation", validation_node)
    graph.add_node("report", report_node)

    graph.add_edge(START, "data_understanding")
    graph.add_edge("data_understanding", "planner")
    graph.add_edge("planner", "data_quality")

    graph.add_conditional_edges(
        "data_quality",
        route_analysis_branches,
        {
            "statistics": "statistics",
            "query": "query",
            "visualization": "visualization",
        },
    )

    graph.add_edge("statistics", "insight")
    graph.add_edge("query", "insight")
    graph.add_edge("visualization", "insight")

    graph.add_edge("insight", "validation")
    graph.add_edge("validation", "report")
    graph.add_edge("report", END)

    return graph.compile()


def _merge_state_update(state: AgentState, node_output: Optional[Dict[str, Any]]) -> None:
    """Merge node updates into local streaming state, appending list-reducer fields."""
    if not node_output:
        return
    for key, val in node_output.items():
        if key in ("execution_trace", "node_errors") and isinstance(val, list):
            existing = list(state.get(key) or [])
            existing.extend(val)
            state[key] = existing  # type: ignore[literal-required]
        else:
            state[key] = val  # type: ignore[literal-required]


def run_analysis(
    df: pd.DataFrame,
    user_question: str,
    *,
    dataset_name: str = "Active Dataset",
    include_query: bool = True,
    conversation_history: Optional[List[Dict[str, Any]]] = None,
    theme: str = "light",
) -> AgentState:
    """Execute the full LangGraph pipeline once and return final AgentState."""
    compiled_graph = build_graph()
    chart_dir = tempfile.mkdtemp(prefix="dataorbit_charts_")

    initial_state: AgentState = {
        "user_question": user_question,
        "dataset_name": dataset_name,
        "dataframe": df,
        "chart_dir": chart_dir,
        "include_query": include_query,
        "full_pipeline": True,
        "theme": theme,
        "conversation_history": conversation_history or [],
        "execution_trace": [],
        "node_errors": [],
    }

    return compiled_graph.invoke(initial_state)


def stream_analysis(
    df: pd.DataFrame,
    user_question: str,
    *,
    dataset_name: str = "Active Dataset",
    include_query: bool = False,
    conversation_history: Optional[List[Dict[str, Any]]] = None,
    theme: str = "light",
) -> Iterator[Tuple[str, AgentState]]:
    """
    Stream the LangGraph pipeline, yielding (node_name, merged_state) as each node completes.
    """
    compiled_graph = build_graph()
    chart_dir = tempfile.mkdtemp(prefix="dataorbit_charts_")

    state: AgentState = {
        "user_question": user_question,
        "dataset_name": dataset_name,
        "dataframe": df,
        "chart_dir": chart_dir,
        "include_query": include_query,
        "full_pipeline": True,
        "theme": theme,
        "conversation_history": conversation_history or [],
        "execution_trace": [],
        "node_errors": [],
    }

    for update in compiled_graph.stream(state, stream_mode="updates"):
        for node_name, node_output in update.items():
            _merge_state_update(state, node_output)
            yield node_name, state
