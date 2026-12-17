# Installation & Deployment Guide

This guide explains how to set up, run, test, and deploy **DataOrbit**.

---

## 1. Prerequisites

- **Python 3.10+** (tested on Python 3.13.7 and 3.11)
- A free Groq API key from [console.groq.com/keys](https://console.groq.com/keys) _(optional if you only use offline profiling, quality checks, cleaning, and visualization)_

---

## 2. Create & Activate Virtual Environment

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
```

---

## 3. Install Dependencies

```bash
pip install -r requirements.txt
```

This installs Streamlit, LangChain, LangGraph, `langchain-groq`, Pandas, Matplotlib, `openpyxl` (`.xlsx`), `xlrd` (`.xls`), `reportlab` (PDF export), and `pytest`.

---

## 4. Configure Environment Variables

Copy `.env.example` to `.env`:

```powershell
copy .env.example .env
```

Edit `.env` and add your Groq API key:

```env
GROQ_API_KEY=gsk_your_actual_key_here
GROQ_MODEL_NAME=openai/gpt-oss-120b
DATAORBIT_MAX_UPLOAD_MB=50
DATAORBIT_MAX_RESULT_ROWS=50
DATAORBIT_LLM_TIMEOUT_SECONDS=45
DATAORBIT_LLM_MAX_RETRIES=2
```

> **Security Note:** Never commit `.env` to Git. It is excluded by `.gitignore`.

---

## 5. Run DataOrbit Locally

```bash
streamlit run main.py
```

Open `http://localhost:8501` in your browser.

---

## 6. Run Automated Tests

```bash
pytest -v
```

All tests run offline without requiring a live Groq API key.

---

## 7. Deployment (Streamlit Community Cloud / Container)

DataOrbit uses relative paths only, requires no local database, and reads configuration from environment variables or Streamlit secrets:

1. Ensure `.env` and `.venv` are **not** committed.
2. Point the hosting platform entrypoint to `main.py`.
3. Provide `GROQ_API_KEY` (and optional `GROQ_MODEL_NAME`) as platform environment variables / secrets.
4. For Docker or Codespaces, `.devcontainer/devcontainer.json` is pre-configured to install `requirements.txt` and launch `streamlit run main.py`.
