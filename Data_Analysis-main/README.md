# DataOrbit — AI-Powered Data Analytics Platform

![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg) ![Streamlit](https://img.shields.io/badge/Streamlit-Dark%20UI-6366F1.svg) ![LangChain](https://img.shields.io/badge/LangChain-LLM-1C3C3C.svg) ![LangGraph](https://img.shields.io/badge/LangGraph-9%20Agents-1C3C3C.svg) ![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)

**DataOrbit** is a modular, security-first, AI-powered data analytics platform built with **Python**, **Streamlit**, **Pandas**, **Matplotlib**, **LangChain**, **LangGraph**, and the **Groq API**.

It combines deterministic statistical computing, data quality auditing, non-destructive interactive cleaning, zero-eval natural-language querying, 10 visualization types, 9-agent LangGraph orchestration, grounded AI insights, and 11-section Markdown/PDF report exports in a dark analytics dashboard.

---

## Key Features

- **Multi-Format Data Ingestion (`core/ingestion.py`)**: Upload **CSV, TSV, XLSX, XLS, and JSON** (auto-detected format, encoding fallback, Excel sheet selection, JSON orientation handling, duplicate column deduplication, size checks, pre-load preview, and bundled sample datasets).
- **Advanced Deterministic Profiling (`core/profiling.py`)**: Column roles (numeric, categorical, datetime, boolean, identifier), constant columns, missing value analysis, IQR outlier detection, skewness, numeric/categorical distributions, memory usage, and Pearson correlation matrices.
- **Data Quality Intelligence (`core/data_quality.py`)**: Transparent 0–100 Quality Score across Completeness, Uniqueness, Consistency, and Validity, cleanly separating **Confirmed Issues**, **Potential Issues**, and **Actionable Recommendations** without mutating your data.
- **Interactive Non-Destructive Cleaning (`core/cleaning.py`)**: Remove duplicates, impute/drop missing values, rename/drop columns, convert dtypes, trim whitespace, normalize text, filter rows, and purge invalid records—with **Preview Before Applying**, before/after metrics, destructive confirmation, **Undo**, **Reset to Original**, and operation history.
- **Zero-Eval Secure Query Engine (`core/query_engine.py`)**: Translates natural-language questions and session follow-ups into a strictly validated `StructuredQuerySpec` executed exclusively via Pandas APIs (**no `eval()` or `exec()`**). Supports filtering, aggregation, ranking, sorting, comparisons, grouping, time-series growth, trends, correlations, distributions, and missing values.
- **Advanced Visualization Studio (`core/visualization.py`)**: Auto-recommended and customizable charts across **10 chart types** (`bar`, `horizontal_bar`, `line`, `area`, `histogram`, `pie`, `scatter`, `box`, `heatmap`, `correlation_matrix`) with PNG downloads.
- **9-Agent LangGraph Pipeline (`agent/graph.py`)**: Conditional routing + parallel execution across **Data Understanding**, **Planner**, **Data Quality**, **Statistics || Query || Visualization**, **Insights**, **Validation**, and **Report**, with retries, timeouts, and observability traces.
- **11-Section Executive Reports (`core/reporting.py`)**: Export professional **Markdown (`.md`)**, **PDF (`.pdf`)** with embedded chart images via ReportLab, and **Statistics CSV (`.csv`)**.
- **Conversational Analytics & Session History (`ui/`)**: Follow-up context within the active session, clear-conversation control, and cross-dataset session history viewer.
- **Observability & Security (`core/logging_utils.py`, `core/validation.py`)**: Secret-redacted structured logs, HTML escaping, filename/path-traversal sanitization, and prompt-injection delimiters for untrusted dataset cells.

---

## Multi-Agent Workflow Architecture

```text
                  User Request
                       |
                       v
              [data_understanding]
                       |
                       v
                   [planner]
                       |
                       v
                 [data_quality]
                       |
             (conditional fan-out)
               /       |       \
              v        v        v
        [statistics] [query] [visualization]   <-- parallel branches
               \       |       /
                v      v      v
                   [insight]
                       |
                       v
                  [validation]
                       |
                       v
                    [report]
                       |
                       v
                      END
```

- **LangChain** (`agent/agents.py`, `core/query_engine.py`, `core/insights.py`) handles LLM calls, structured Pydantic schemas, and prompt templates.
- **LangGraph** (`agent/graph.py`, `agent/nodes/pipeline_nodes.py`, `agent/state.py`) manages shared typed state, conditional fan-out, parallel merge, error isolation, and execution tracing.
- **Core Deterministic Engines** (`core/`) guarantee that all numerical calculations use real dataset values—never LLM guesses.

---

## Repository Structure

```text
Data_Analysis-main/
├── main.py                      # Streamlit entrypoint & 11-page router
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template (no real secrets)
├── .streamlit/config.toml         # Dark analytics theme & server settings
├── agent/
│   ├── __init__.py
│   ├── state.py                 # Typed AgentState + trace/error reducers
│   ├── agents.py                # Groq LLM gateway, retries, planner/stats/viz/validation/report
│   ├── graph.py                 # 9-node conditional + parallel LangGraph pipeline
│   └── nodes/
│       ├── __init__.py
│       └── pipeline_nodes.py    # Isolated LangGraph node wrappers
├── core/
│   ├── __init__.py
│   ├── config.py                # Typed env config & model presets
│   ├── logging_utils.py         # Structured logging with secret redaction
│   ├── validation.py            # Security validators, HTML escape, prompt sanitization
│   ├── ingestion.py             # CSV, TSV, XLSX, XLS, JSON loader & normalizer
│   ├── profiling.py             # Deterministic statistical profiling
│   ├── data_quality.py          # Quality scoring & confirmed/potential issue detection
│   ├── cleaning.py              # Non-destructive cleaning manager (preview/undo/reset)
│   ├── query_engine.py          # Zero-eval constrained analytical query engine
│   ├── visualization.py         # 10 chart types + auto-recommendation
│   ├── insights.py              # Numerically grounded insights engine
│   └── reporting.py             # 11-section Markdown, PDF (ReportLab), CSV exporter
├── ui/
│   ├── __init__.py
│   ├── theme.py                 # Dark analytics CSS & safe HTML helpers
│   ├── state.py                 # Session state, caching, conversation & history helpers
│   ├── components/              # Sidebar navigation & pipeline diagram
│   └── pages/                   # 11 modular workspace sections
├── tests/                       # Offline pytest suite (mocked LLM calls)
├── data/                        # Bundled sample CSV datasets
└── docs/                        # Audit, installation, LangChain, LangGraph & final reports
```

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend / Dashboard | Streamlit (dark theme) |
| Data & Numerics | Pandas, NumPy |
| Visualization | Matplotlib |
| LLM & Structured Output | LangChain, `langchain-groq` (Groq API) |
| Agent Orchestration | LangGraph |
| File Parsing | `openpyxl` (`.xlsx`), `xlrd` (`.xls`), Pandas CSV/TSV/JSON |
| PDF Reporting | ReportLab |
| Testing | Pytest |

---

## Installation & Running Locally

See [docs/INSTALL.md](docs/INSTALL.md) for full details. Quick start:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows (or: cp .env.example .env on Linux/macOS)
# Add your GROQ_API_KEY inside .env

streamlit run main.py
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GROQ_API_KEY` | *(required for AI)* | Groq API key from [console.groq.com/keys](https://console.groq.com/keys) |
| `GROQ_MODEL_NAME` | `openai/gpt-oss-120b` | Groq chat model (configurable in `.env` or **Settings**) |
| `DATAORBIT_MAX_UPLOAD_MB` | `50` | Maximum allowed dataset file size in MB |
| `DATAORBIT_MAX_RESULT_ROWS` | `50` | Maximum rows returned per query result |
| `DATAORBIT_LLM_TIMEOUT_SECONDS` | `45` | Timeout per Groq API call |
| `DATAORBIT_LLM_MAX_RETRIES` | `2` | Retries on transient LLM errors |
| `DATAORBIT_LOG_LEVEL` | `INFO` | Logging verbosity (`INFO`, `DEBUG`, `WARNING`) |

---

## Running Automated Tests

All core tests run offline without external API access (LLM calls are mocked):

```bash
pytest -v
```

---

## Security Safeguards

- **Zero `eval()` / `exec()`**: All natural-language queries compile to a constrained Pydantic `StructuredQuerySpec` validated against exact DataFrame columns, whitelisted operators, and row limits.
- **Untrusted Data Isolation**: Dataset values embedded in LLM prompts are length-bounded, stripped of control characters, filtered for prompt-injection phrases, and enclosed in `<UNTRUSTED_DATASET_...>` tags.
- **XSS & Traversal Prevention**: All filenames and UI strings rendered in HTML pass through `html.escape()` and path-traversal sanitizers (`sanitize_filename`, `ensure_path_within`).
- **Secret Protection**: `.env` is gitignored, secrets are never logged (automatic redaction filter), and runtime session keys entered in Settings stay strictly in process memory.

---

## Deployment Readiness (Streamlit Community Cloud)

1. Push the repository **without** `.env` or `.venv` (both are ignored in `.gitignore`).
2. Create a new app on Streamlit Community Cloud pointing to `main.py`.
3. Add `GROQ_API_KEY` (and optionally `GROQ_MODEL_NAME`) in Streamlit's **App Secrets** (`Secrets` TOML panel).
4. `.streamlit/config.toml` automatically sets headless server mode, 200 MB server upload limit, and dark theme.

---

## Limitations & Troubleshooting

- **LLM Features Without API Key**: Profiling, Data Quality, Data Cleaning, Explorer, Visualization Studio, and deterministic Reports work 100% offline; AI query planning and narrative synthesis require a valid `GROQ_API_KEY`.
- **Session Memory**: Conversation and analysis history are intentionally session-scoped (no mandatory database). Refreshing the browser clears session state.
- **Very Large Files**: Files exceeding `DATAORBIT_MAX_UPLOAD_MB` are rejected upfront to protect memory.
- **Groq Timeout / Rate Limits**: Adjust `GROQ_MODEL_NAME` in **Settings** (e.g., `llama-3.1-8b-instant`) or increase `DATAORBIT_LLM_TIMEOUT_SECONDS`.

---

## Roadmap

- Optional Parquet & DuckDB connector for multi-million-row datasets
- Interactive Plotly chart zoom/hover mode alongside static PNG exports
- Saved cleaning recipe JSON export/import for repeatable ETL pipelines
