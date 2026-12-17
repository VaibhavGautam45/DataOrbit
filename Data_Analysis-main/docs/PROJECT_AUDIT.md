# DataOrbit — Repository Audit & Baseline Report

**Audit Date:** 2026-12-18  
**Target Directory:** `D:\DataOrbit\Data_Analysis-main`  
**Python Environment:** Python 3.13.7 (`.venv` active with Streamlit 1.68.0, LangChain 1.7.0, LangGraph 1.3.4, Pandas 3.1.2, Matplotlib 3.11.2, Groq 1.7.0)

---

## 1. Baseline Verification Results

| Check | Result | Notes |
|---|---|---|
| Git status | Clean/untracked | Branch `main`, `No commits yet`, all initial files untracked; `.env` is ignored via `.gitignore`. |
| Module imports (`agent.agents`, `agent.graph`) | Passed | `API key configured: True`, default model `openai/gpt-oss-120b`. |
| Streamlit startup (`streamlit run main.py`) | Passed | Served HTTP `200` on headless test port `8599`. |
| Automated tests (`pytest`) | Not present | No `tests/` directory and `pytest` was not installed in `.venv`. |
| Sample datasets (`data/`) | 4 CSVs present | `sample_data.csv` (41 rows), `organizations-1000.csv` (1000 rows), `snakes_count_1000.csv` (1000 rows), `annual-enterprise-survey-2025-financial-year-provisional-size-bands.csv` (23,220 rows). |

---

## 2. Existing Architecture

The repository implements an agentic CSV analytics demo with three main source files:

1. **`main.py` (701 lines)** — Monolithic Streamlit UI handling page configuration, custom light-theme CSS with dark sidebar, session state, CSV loading, dataset preview/column profile/summary statistics, question input + suggestion pills, live workflow status streaming, and tabbed results (`Answer`, `Statistics`, `Charts`, `AI Insights`, `Final Report`).
2. **`agent/agents.py` (868 lines)** — Combines Groq LLM configuration, LangChain LCEL chains, deterministic Pandas statistics, Matplotlib chart generation, and an AST-validated `eval()` Query Agent:
   - `get_llm()` / `is_api_key_configured()` (Groq API via `ChatGroq`)
   - `AnalysisPlan` + `run_planner_agent()` (structured output)
   - `compute_statistics()` (pure Pandas summary + verified grouped summary)
   - `create_charts()` (Matplotlib: `bar`, `histogram`, `pie`, `scatter`)
   - `run_insight_agent()` (LCEL markdown insights)
   - `run_report_agent()` (LLM executive summary + deterministic Markdown tables)
   - `run_query_agent()` (numeric companion augmentation, verified total-category detection, AST-checked pandas expression `eval()`, and grounded `phrase_answer()`).
3. **`agent/graph.py` (176 lines)** — LangGraph `StateGraph` (`AgentState`) orchestrating:
   `START -> planner -> (statistics || visualization) -> insight -> report -> END` via `run_analysis()` and `stream_analysis()`.

---

## 3. Existing Features (Must Preserve)

- Upload CSV or load bundled sample CSVs from `data/`.
- Column-name quote/whitespace cleaning (e.g., `"Game Number", "Game Length"` in `snakes_count_1000.csv`).
- Dataset metrics (rows, columns, numeric columns, missing %, duplicate rows), preview (`head(100)`), column profile, and `describe()`.
- Question interface with clickable suggestion pills and query history.
- Direct grounded Q&A (`run_query_agent`) with numeric-like column companion detection (`_numeric`) and arithmetic double-count protection (`_detect_verified_total_categories`) for long-format survey data.
- Parallel LangGraph execution of Statistics and Visualization nodes, streaming node completion updates to the Streamlit UI.
- Downloadable Markdown report.
- Session reset and temporary chart directory cleanup.

---

## 4. Existing Dependencies (`requirements.txt`)

- `streamlit` (1.68.0 in `.venv`)
- `langchain` (1.7.0)
- `langchain-groq` (1.2.1)
- `langgraph` (1.3.4)
- `python-dotenv` (1.2.4)
- `pandas` (3.1.2)
- `matplotlib` (3.11.2)
- `typing_extensions` (4.16.0)

*Gap:* Missing `openpyxl` / `xlrd` for Excel ingestion, `reportlab` for PDF report export, and `pytest` for automated testing.

---

## 5. Technical Weaknesses

1. **Monolithic UI & Logic Coupling**: `main.py` mixes CSS, file ingestion, profiling logic, and multi-tab rendering in a single file; `agent/agents.py` mixes LLM prompts, deterministic stats, plotting, and expression execution.
2. **Single-Format Ingestion**: Only `.csv` is supported; no `.tsv`, `.xlsx`, `.xls`, or `.json` support, no encoding fallback (e.g., `latin-1`/`cp1252`), no file size check in code, and `_clean_column_names()` silently aborts if normalization creates duplicate names.
3. **Hardcoded Model & Unconfigurable Caching**: `GROQ_MODEL_NAME = "openai/gpt-oss-120b"` is hardcoded (contrary to `README.md` which mentions `llama-3.3-70b-versatile`) and `@lru_cache(maxsize=1)` prevents changing model/temperature/settings at runtime.
4. **No Retry/Timeout/Observability**: LLM calls have no retry logic, timeout bounds, or structured logging. `planner_node`, `statistics_node`, and `visualization_node` in `agent/graph.py` lack error isolation.
5. **Limited Analytical Capabilities**:
   - No dedicated deep profiling (skewness, kurtosis, quantiles, IQR outliers, constant/ID column detection, correlation matrix, memory usage).
   - No Data Quality Agent or quality score.
   - No interactive Data Cleaning workspace (undo/reset/preview/history).
   - Visualization supports only 4 chart types and lacks horizontal bar, line, area, box plot, heatmap, correlation matrix, auto-recommendation, and per-chart download.
   - No conversational follow-up context across Q&A turns.
   - Report lacks Data Quality, Methodology, Recommendations, Limitations, Conclusion, PDF export, and CSV tabular export.
6. **Pandas 3.x String Dtype Sensitivity**: `.venv` runs `pandas 3.1.2` where string columns may use `str`/`StringDtype` instead of `object`; several modules must consistently handle `pd.api.types.is_string_dtype` alongside `object`/`category`.
7. **Zero Automated Tests**: No unit or integration test coverage exists.

---

## 6. Security Concerns

1. **AST-Validated `eval()` Attack Surface (`agent/agents.py:753`)**:
   - `execute_query_expression()` calls `compile()` + `eval()`. Although `_SafeExpressionValidator` blocks `_`-prefixed attributes and `_BLOCKED_ATTR_NAMES`, methods such as `df.eval()`, `df.query()`, `df.plot`, `df.style`, or exponential arithmetic (`10 ** 10**8`) and recursive `lambda` expressions are NOT blocked.
   - **Remediation**: Replace `eval()`/`exec()` completely with a **constrained declarative query plan schema** (structured filter, group-by, aggregation, sort, top/bottom, time-series, correlation, distribution, missing-value, pivot/comparison operations) executed through explicit, validated Pandas API calls with strict row/time/value limits.
2. **Prompt Injection via Dataset Contents**:
   - `_profile_dataframe()` and `df.head(3).to_string()` inject raw cell values directly into LLM prompts without truncation or untrusted-data boundaries. Malicious cell text could attempt to override system instructions.
   - **Remediation**: Truncate cell previews, strip control characters, wrap data profiles in explicit untrusted-data delimiters, and enforce strict schema validation on all LLM outputs.
3. **Unescaped Filename in HTML (`main.py:428`)**:
   - `section_title("Dataset overview", f"Source: <b>{st.session_state['file_name']}</b>")` renders an uploaded filename inside `unsafe_allow_html=True` without HTML escaping.
   - **Remediation**: Escape all user/file-derived strings with `html.escape()` before any HTML rendering.
4. **Temporary File Lifecycle**:
   - `tempfile.mkdtemp(prefix="ai_data_analyst_charts_")` directories can linger if workflows abort or sessions expire.
   - **Remediation**: Centralize temp directory management with deterministic cleanup on reset, replacement, and stale-dir pruning.
5. **Resource Exhaustion**:
   - No explicit max row/column guardrails or LLM prompt size limits on very large datasets.

---

## 7. Planned Target Architecture

```text
DataOrbit/
├── main.py                  # Slim Streamlit entrypoint + page router + dark analytics theme
├── .env.example             # GROQ_API_KEY, GROQ_MODEL_NAME, timeouts, limits
├── requirements.txt         # Minimal, explicit dependencies
├── agent/
│   ├── __init__.py
│   ├── state.py             # Typed AgentState + execution metadata
│   ├── agents.py            # Groq LLM factory, retry/timeout wrapper, backwards-compatible exports
│   ├── graph.py             # Upgraded conditional + parallel LangGraph pipeline
│   └── nodes/               # Modular LangGraph nodes (data understanding, planner, quality, stats, query, viz, insights, validation, report)
├── core/
│   ├── __init__.py
│   ├── config.py            # Env configuration, limits, model options
│   ├── logging_utils.py     # Structured logging with secret redaction
│   ├── validation.py        # Security validators, HTML escaping, prompt sanitization, upload checks
│   ├── ingestion.py         # Multi-format loader (CSV, TSV, XLSX, XLS, JSON)
│   ├── profiling.py         # Deterministic deep dataset profiling
│   ├── data_quality.py      # Deterministic quality checks + transparent scoring + AI summary
│   ├── cleaning.py          # Non-destructive cleaning engine with preview, undo, reset, history
│   ├── query_engine.py      # Zero-eval constrained analytical query schema + execution engine
│   ├── visualization.py     # 10 chart types + auto-recommendation + styling + export
│   ├── insights.py          # Grounded multi-dimensional statistical insights
│   └── reporting.py         # Markdown, PDF (ReportLab), and CSV export generator
├── ui/
│   ├── __init__.py
│   ├── theme.py             # Professional dark analytics dashboard CSS & helpers
│   ├── state.py             # Session state, history, conversation context, temp cleanup
│   ├── components/          # Reusable UI widgets (sidebar, metrics, charts, pipeline view)
│   └── pages/               # 11 modular Streamlit workspace sections
└── tests/                   # Comprehensive pytest suite (offline, mocked LLM)
```

---

## 8. Compatibility Risks

- **Windows Path & File Locking**: Open temp chart PNGs or PDFs must be closed cleanly before deletion; use `pathlib.Path` and `tempfile` safely.
- **Pandas 3.1.2 Compatibility**: String columns may be `str`/`StringDtype` rather than `object`, `groupby(..., observed=False)` and `DataFrame.to_numeric` behaviors require explicit checks; `df.select_dtypes(include=["object", "category", "string", "str"])` or `pd.api.types.is_string_dtype` should be used consistently.
- **Backward Compatibility**: Any existing imports from `agent.agents` (`GROQ_MODEL_NAME`, `is_api_key_configured`, `run_query_agent`, `run_planner_agent`, `compute_statistics`, `create_charts`, `run_insight_agent`, `run_report_agent`, `AnalysisPlan`) and `agent.graph` (`AgentState`, `build_graph`, `run_analysis`, `stream_analysis`) must continue to work cleanly.

