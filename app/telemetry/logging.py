"""Structured JSON logs. High-cardinality detail (request_id, tenant_id, predicted
vs actual ms) goes here, not into metric labels. Never logs prompts or API keys."""
from __future__ import annotations

import json
import logging
import sys
import time

_FORBIDDEN = {"prompt", "api_key", "x-api-key", "authorization", "text"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        d = {"ts": time.time(), "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        extra = getattr(record, "fields", None)
        if extra:
            d.update({k: v for k, v in extra.items() if k.lower() not in _FORBIDDEN})
        if record.exc_info:
            d["exc"] = self.formatException(record.exc_info)
        return json.dumps(d, default=str)


def setup(level: str = "INFO") -> None:
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [h]
    root.setLevel(level)


def log(logger: logging.Logger, level: int, msg: str, **fields) -> None:
    logger.log(level, msg, extra={"fields": fields})
