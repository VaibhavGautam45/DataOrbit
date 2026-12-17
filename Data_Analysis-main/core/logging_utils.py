"""
core/logging_utils.py
---------------------
Structured observability logging with automatic secret redaction and an
in-memory session ring buffer so diagnostics can be inspected without leaking secrets.
"""

from __future__ import annotations

import json
import logging
import re
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List

from core.config import get_config

_SECRET_PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9_\-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"(?i)(api[_-]?key|authorization|bearer|token|secret)\s*[:=]\s*['\"]?([^\s'\",;]+)"),
]

_LOG_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=300)


def redact_secrets(text: str) -> str:
    """Mask API keys or bearer tokens from log strings."""
    if not text:
        return text
    masked = text
    for pat in _SECRET_PATTERNS:
        if pat.groups >= 2:
            masked = pat.sub(lambda m: f"{m.group(1)}=***REDACTED***", masked)
        else:
            masked = pat.sub("***REDACTED***", masked)
    return masked


class _SecretRedactingFilter(logging.Filter):
    """Logging filter that strips potential credentials from every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(a) if isinstance(a, str) else a for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def get_logger(name: str = "dataorbit") -> logging.Logger:
    """Return a configured logger with secret redaction."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        handler.setFormatter(formatter)
        handler.addFilter(_SecretRedactingFilter())
        logger.addHandler(handler)
    cfg = get_config()
    level = getattr(logging, cfg.log_level, logging.INFO)
    logger.setLevel(level)
    logger.propagate = False
    return logger


def log_event(
    event: str,
    *,
    level: str = "INFO",
    logger_name: str = "dataorbit",
    **fields: Any,
) -> Dict[str, Any]:
    """
    Emit a structured log event and store a sanitized copy in the ring buffer.
    """
    safe_fields: Dict[str, Any] = {}
    for key, val in fields.items():
        if any(s in key.lower() for s in ("api_key", "secret", "token", "password")):
            safe_fields[key] = "***REDACTED***"
        elif isinstance(val, str):
            safe_fields[key] = redact_secrets(val)[:500]
        else:
            safe_fields[key] = val

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "level": level.upper(),
        "event": event,
        **safe_fields,
    }
    _LOG_BUFFER.append(entry)

    logger = get_logger(logger_name)
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn("%s", json.dumps(entry, default=str))
    return entry


def get_recent_logs(limit: int = 100) -> List[Dict[str, Any]]:
    """Return the most recent structured log events (newest last)."""
    if limit <= 0:
        return []
    items = list(_LOG_BUFFER)
    return items[-limit:]


def clear_log_buffer() -> None:
    """Clear the in-memory structured log buffer."""
    _LOG_BUFFER.clear()

