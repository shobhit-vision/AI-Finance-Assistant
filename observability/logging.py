"""Structured logging setup. Redacts nothing itself — sensitive-data
redaction happens at the source (agents/safety.py) before anything reaches
a log call, so logs never contain secrets to begin with.
"""
from __future__ import annotations

import logging
import sys

from app.config import settings


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    root = logging.getLogger()
    root.setLevel(settings.log_level)
    root.handlers = [handler]

    # Quiet noisy third-party loggers unless we're debugging
    if settings.log_level != "DEBUG":
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("apscheduler").setLevel(logging.WARNING)
