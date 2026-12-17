# How LangChain Is Used In DataOrbit

This document explains where and why **LangChain** (`langchain`, `langchain-core`, `langchain-groq`) is used across DataOrbit.

## Separation of Responsibilities

- **LangChain** talks to the Groq LLM: prompt templates, structured Pydantic output, retry/timeout configuration, and output parsing.
- **LangGraph** (`agent/graph.py`) controls workflow orchestration: shared state, conditional routing, parallel execution, and error recovery.
- **Core Deterministic Engines** (`core/`) perform all real numerical computation, data quality scoring, cleaning, visualization, and zero-eval Pandas querying.

## Where LangChain Is Used

1. **LLM Gateway & Retry Configuration (`agent/agents.py`)**
   - `get_llm()` builds `ChatGroq` using `GROQ_API_KEY`, `GROQ_MODEL_NAME` (configurable via `.env` or **Settings**), `DATAORBIT_LLM_TIMEOUT_SECONDS`, and `DATAORBIT_LLM_MAX_RETRIES`.
   - `invoke_with_retry()` wraps transient LLM calls with bounded exponential backoff.

2. **Planner Agent (`agent/agents.py :: run_planner_agent`)**
   - Uses `llm.with_structured_output(AnalysisPlan)` to turn a user question and sanitized schema preview into a typed `AnalysisPlan` (`intent_summary`, `relevant_columns`, `groupby_column`, `metric_column`, `chart_types`, `needs_statistics`, `needs_visualization`, `needs_query`).
   - Falls back deterministically via `fallback_analysis_plan()` if the LLM is unavailable or returns invalid output.

3. **Zero-Eval Query Planning & Grounded Phrasing (`core/query_engine.py`)**
   - `plan_structured_query()` uses `llm.with_structured_output(StructuredQuerySpec)` to output a **declarative analytical specification** (`operation_type`, `filters`, `groupby_columns`, `metric_column`, `aggregation`, `time_granularity`, `limit`).
   - **No `eval()` or `exec()` is ever used.** `execute_structured_query()` validates every column and operator against the active DataFrame and runs deterministic Pandas operations.
   - `phrase_query_answer()` formats only the already-computed result into natural language, supporting session conversation context for follow-up questions.

4. **Grounded Insights & Executive Summary (`core/insights.py`, `agent/agents.py`)**
   - `generate_grounded_ai_insights()` computes deterministic `GroundedInsight` facts first, wraps them in `<UNTRUSTED_DATASET_...>` tags, and asks the LLM to synthesize concise business insights without inventing numbers or claiming unsupported causation.
   - `run_report_agent()` uses `ChatPromptTemplate | llm | StrOutputParser()` for the Executive Summary paragraph and builds the remaining 10 sections deterministically.
