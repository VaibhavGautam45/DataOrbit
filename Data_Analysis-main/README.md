# DataOrbit v1.0.0 — Intelligent Data Analytics Workspace

![Python](https://img.shields.io/badge/python-3.10%2B-89977B.svg) ![Streamlit](https://img.shields.io/badge/Streamlit-3D%20Liquid%20Glass%20UI-C77F62.svg) ![LangChain](https://img.shields.io/badge/LangChain-LLM-B6A58A.svg) ![LangGraph](https://img.shields.io/badge/LangGraph-9%20Agents-89977B.svg) ![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)

## 1. Project Overview

**DataOrbit** is a modular, security-hardened, AI-powered data analytics platform built with **Python**, **Streamlit**, **Pandas**, **Matplotlib**, **LangChain**, **LangGraph**, and the **Groq API**. It pairs deterministic statistical engines with a 9-agent LangGraph pipeline and a warm natural **3D Liquid Glass UI** (Light primary theme + Dark theme toggle).

---

## 2. Features

- **Multi-Format Ingestion**: CSV, TSV, XLSX, XLS, and JSON (`records`, `columns`, `index`, `split`, `values`, NDJSON) with encoding fallback, Excel sheet selection, duplicate column deduplication, ZIP-bomb checks, and pre-load preview.
- **Deterministic Profiling**: Column role inference, missing-value analysis, IQR outlier detection, skewness, numeric/categorical distributions, memory usage, and correlation matrices.
- **Non-Mutating Data Quality Agent**: Transparent 0–100 quality score across Completeness, Uniqueness, Consistency, and Validity, separating Confirmed Issues, Potential Issues, and Recommendations.
- **Interactive Cleaning Workspace**: Non-destructive transformations with preview-before-apply, before/after comparison, destructive confirmation, Undo, Reset to Original, and operation history.
- **Zero-Eval Secure Query Engine**: Translates natural-language questions and session follow-ups into a validated `StructuredQuerySpec` executed exclusively via Pandas (**zero `eval()` or `exec()`**).
- **10 Theme-Adaptive Chart Types**: `bar`, `horizontal_bar`, `line`, `area`, `histogram`, `pie`, `scatter`, `box`, `heatmap`, and `correlation_matrix` with auto-recommendation and PNG export.
- **9-Agent LangGraph Orchestration**: Conditional routing + parallel execution across Data Understanding, Planner, Data Quality, Statistics, Query, Visualization, Insights, Validation, and Report.
- **11-Section Executive Reports**: Export Markdown (`.md`), ReportLab PDF (`.pdf` with embedded charts), and Statistics CSV (`.csv`).
- **Light & Dark Liquid Glass UI**: Persistent Light/Dark theme switch, CSS 3D organic liquid orb hero (with `prefers-reduced-motion` support), Provider Health indicator, conversational history, and secret-redacted observability logs.

---

## 3. Screenshots

*Run `streamlit run main.py` locally to preview the Light (warm cream/sage/terracotta) and Dark (deep olive/charcoal) 3D Liquid Glass workspaces across all 11 navigation sections.*

---

## 4. Architecture

```text
Data_Analysis-main/
├── main.py                      # Streamlit entrypoint & 11-page router
├── requirements.txt             # Python dependencies
├── .env.example                 # Env template (no secrets)
├── .streamlit/config.toml         # Light primary theme & server settings
├── agent/
│   ├── state.py                 # Typed AgentState + parallel reducers
│   ├── agents.py                # Groq LLM gateway, provider health, retries
│   ├── graph.py                 # 9-node conditional + parallel LangGraph pipeline
│   └── nodes/pipeline_nodes.py  # Isolated node wrappers
├── core/
│   ├── config.py                # Env configuration & model presets
│   ├── logging_utils.py         # Secret-redacted structured logging
│   ├── validation.py            # Security validators, HTML escape, prompt sanitization
│   ├── ingestion.py             # Multi-format loader + XLSX ZIP safety
│   ├── profiling.py             # Deterministic profiling engine
│   ├── data_quality.py          # Non-mutating quality scoring
│   ├── cleaning.py              # Non-destructive CleaningManager
│   ├── query_engine.py          # Zero-eval StructuredQuerySpec engine
│   ├── visualization.py         # 10 theme-adaptive chart types
│   ├── insights.py              # Grounded deterministic + AI insights
│   └── reporting.py             # 11-section MD, PDF, and CSV exporter
├── ui/
│   ├── theme.py                 # Warm Light/Dark CSS tokens & 3D Liquid Orb
│   ├── state.py                 # Session state, cache versioning, temp pruning
│   ├── components/              # Sidebar (theme switch, health) & pipeline view
│   └── pages/                   # 11 modular workspace sections
├── tests/                       # 25-test offline pytest suite
├── data/                        # Bundled sample CSV datasets
└── docs/                        # Audit, install, LangChain/LangGraph & release reports
```

---

## 5. Technology Stack

Python 3.10+ · Streamlit · Pandas · NumPy · Matplotlib · LangChain · `langchain-groq` · LangGraph · OpenPyXL · xlrd · ReportLab · Pytest

---

## 6. Installation

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1   # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

---

## 7. Environment Setup

```powershell
copy .env.example .env
```

Set `GROQ_API_KEY` (and optionally `GROQ_MODEL_NAME`, default `openai/gpt-oss-120b`) in `.env`. Never commit `.env`.

---

## 8. Running Locally

```powershell
streamlit run main.py
```

---

## 9. Supported File Formats

- `.csv` (UTF-8-SIG, UTF-8, CP1252, Latin-1 encoding fallback)
- `.tsv` (tab-delimited)
- `.xlsx` (with ZIP-bomb check & sheet selection)
- `.xls` (legacy Excel via `xlrd`)
- `.json` (`auto`, `records`, `columns`, `index`, `split`, `values`, NDJSON)

---

## 10. AI Configuration

- Provider: **Groq** via `ChatGroq` (`GROQ_API_KEY`, `GROQ_MODEL_NAME`).
- Includes bounded retries (`DATAORBIT_LLM_MAX_RETRIES`), timeouts (`DATAORBIT_LLM_TIMEOUT_SECONDS`), and a live **Provider Health Indicator** in **Dashboard**, **Sidebar**, and **Settings**.
- Deterministic profiling, quality, cleaning, visualization, and fallback reporting remain fully usable when offline or without an API key.

---

## 11. Multi-Agent Workflow

`START -> data_understanding -> planner -> data_quality -> [statistics || query || visualization] -> insight -> validation -> report -> END`

See [docs/LANGGRAPH_USAGE.md](docs/LANGGRAPH_USAGE.md) and [docs/LANGCHAIN_USAGE.md](docs/LANGCHAIN_USAGE.md).

---

## 12. Security Notes

- **Zero `eval()`/`exec()`** in query execution.
- **Prompt Injection Defense**: Dataset cells sanitized and wrapped in `<UNTRUSTED_DATASET_...>` tags.
- **Upload & Archive Safety**: File size bounds (`DATAORBIT_MAX_UPLOAD_MB`), ZIP uncompressed-size cap for `.xlsx`, path traversal sanitization, HTML escaping, and secret-redacted logs.

---

## 13. Testing

```powershell
.venv\Scripts\python.exe -m pytest -v
```

---

## 14. Deployment

- **Streamlit Community Cloud**: Point entrypoint to `main.py`, ensure `.env` and `.venv` are not committed, and configure `GROQ_API_KEY` in App Secrets.
- **Alternative (Docker / VPS)**: Use `.devcontainer/devcontainer.json` or run `streamlit run main.py --server.headless true --server.port 8501` behind a reverse proxy if datasets exceed Community Cloud memory limits.

---

## 15. Limitations

- Session history and conversations are stored in Streamlit session state (no persistent database).
- Live AI features require a valid `GROQ_API_KEY` and network access.

---

## 16. Future Roadmap

- Optional Parquet/DuckDB backend for multi-million-row datasets.
- Exportable/importable cleaning recipe JSON pipelines.
