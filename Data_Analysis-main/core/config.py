"""
core/config.py
--------------
Centralized configuration loaded from environment variables (.env).
Never hardcodes API keys or secrets.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Tuple

from dotenv import load_dotenv

load_dotenv()

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

AVAILABLE_GROQ_MODELS: Tuple[str, ...] = (
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
    "qwen/qwen3-32b",
)


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def _env_float(name: str, default: float, minimum: float = 0.0) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, float(raw))
    except ValueError:
        return default


@dataclass(frozen=True)
class AppConfig:
    """Typed runtime configuration for DataOrbit."""

    groq_model_name: str
    max_upload_mb: int
    max_rows_for_profiling: int
    max_result_rows: int
    llm_timeout_seconds: float
    llm_max_retries: int
    log_level: str


def get_config() -> AppConfig:
    """Read current environment configuration (does not cache API key)."""
    model = os.getenv("GROQ_MODEL_NAME", "").strip() or DEFAULT_GROQ_MODEL
    return AppConfig(
        groq_model_name=model,
        max_upload_mb=_env_int("DATAORBIT_MAX_UPLOAD_MB", 50, minimum=1),
        max_rows_for_profiling=_env_int("DATAORBIT_MAX_ROWS_PROFILING", 250_000, minimum=1000),
        max_result_rows=_env_int("DATAORBIT_MAX_RESULT_ROWS", 50, minimum=5),
        llm_timeout_seconds=_env_float("DATAORBIT_LLM_TIMEOUT_SECONDS", 45.0, minimum=5.0),
        llm_max_retries=_env_int("DATAORBIT_LLM_MAX_RETRIES", 2, minimum=0),
        log_level=os.getenv("DATAORBIT_LOG_LEVEL", "INFO").strip().upper() or "INFO",
    )


def get_groq_api_key() -> str:
    """Return the configured GROQ_API_KEY, or empty string if missing/placeholder."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or key == "your_key_here":
        return ""
    return key


def is_api_key_configured(override_key: str | None = None) -> bool:
    """Return True when a non-placeholder Groq API key is present."""
    if override_key is not None:
        cleaned = override_key.strip()
        return bool(cleaned) and cleaned != "your_key_here"
    return bool(get_groq_api_key())

