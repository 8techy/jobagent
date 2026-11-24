"""Structured JSON logging with request/tenant context (spec 8.5)."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
user_id_var: ContextVar[str | None] = ContextVar("user_id", default=None)
application_id_var: ContextVar[str | None] = ContextVar("application_id", default=None)

# Keys whose values must never reach logs, even if passed via `extra=`.
_REDACT_KEYS = {"password", "token", "secret", "authorization", "cookie", "api_key", "otp"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "trace_id": trace_id_var.get(),
            "user_id": user_id_var.get(),
            "application_id": application_id_var.get(),
        }
        for key, value in getattr(record, "ctx", {}).items():
            payload[key] = "[REDACTED]" if key.lower() in _REDACT_KEYS else value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    for noisy in ("uvicorn.access",):
        logging.getLogger(noisy).handlers = []
        logging.getLogger(noisy).propagate = True


def init_sentry(dsn: str | None, env: str) -> None:
    if not dsn:
        return
    try:
        import sentry_sdk
    except ImportError:  # optional extra
        logging.getLogger(__name__).warning("SENTRY_DSN set but sentry-sdk not installed")
        return
    sentry_sdk.init(dsn=dsn, environment=env, send_default_pii=False, traces_sample_rate=0.0)
