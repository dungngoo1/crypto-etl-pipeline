"""Shared structured logging helpers for pipeline entrypoints."""
import json
import logging
import sys
from datetime import datetime, timezone
from typing import TextIO


_SENSITIVE_PARTS = ("password", "secret", "token", "api_key", "apikey")
_RESERVED_FIELDS = set(logging.LogRecord(None, 0, "", 0, "", (), None).__dict__)


def _is_sensitive(name):
    normalized = name.lower()
    return any(part in normalized for part in _SENSITIVE_PARTS)


class JsonFormatter(logging.Formatter):
    """Serialize a log record without serializing arbitrary exception payloads."""

    def format(self, record):
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key in _RESERVED_FIELDS or key.startswith("_") or _is_sensitive(key):
                continue
            payload[key] = value
        return json.dumps(payload, default=str, sort_keys=True)


def configure_logging(level=logging.INFO, stream=None):
    """Install exactly one project handler on the root logger."""
    root = logging.getLogger()
    root.setLevel(level)
    for handler in list(root.handlers):
        if getattr(handler, "_pipeline_handler", False):
            root.removeHandler(handler)
            handler.close()

    handler = logging.StreamHandler(stream if stream is not None else sys.stderr)
    handler._pipeline_handler = True
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)


def get_context_logger(name, **context):
    """Return a logger adapter containing only safe execution context."""
    safe_context = {
        key: value for key, value in context.items() if not _is_sensitive(key)
    }
    return logging.LoggerAdapter(logging.getLogger(name), safe_context)
