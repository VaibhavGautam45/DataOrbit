"""
agent/state.py
--------------
Typed shared state and observability structures for the DataOrbit LangGraph workflow.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict

import pandas as pd


class AgentState(TypedDict, total=False):
    """Shared state passed between every node in the DataOrbit multi-agent graph."""

    user_question: str
    dataset_name: str
    dataframe: pd.DataFrame
    chart_dir: str
    conversation_history: List[Dict[str, Any]]
    include_query: bool
    full_pipeline: bool
    theme: str

    # Agent outputs
    profile: Any  # core.profiling.DatasetProfile
    data_understanding: Dict[str, Any]
    plan: Any  # agent.agents.AnalysisPlan
    quality_report: Any  # core.data_quality.DataQualityReport
    statistics: Dict[str, Any]
    query_result: Any  # core.query_engine.QueryResult
    charts: List[Dict[str, str]]
    insights_bundle: Any  # core.insights.InsightsBundle
    insights: str
    validation_report: Dict[str, Any]
    report_payload: Any  # core.reporting.ReportPayload
    report: str

    # Observability & isolated error tracking (safe across parallel branches)
    execution_trace: Annotated[List[Dict[str, Any]], operator.add]
    node_errors: Annotated[List[str], operator.add]
    error: Optional[str]

