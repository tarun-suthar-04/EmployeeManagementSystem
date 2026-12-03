"""Structured logging configuration."""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

_DEFAULT_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
_LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def configure_logging(log_dir: Path | None = None, level_name: str | None = None) -> logging.Logger:
    """Configure application logging with rotating file and console handlers."""
    target_dir = log_dir or _DEFAULT_LOG_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    resolved_level_name = (level_name or os.environ.get("EMPLOYEE_LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, resolved_level_name, logging.INFO)

    root_logger = logging.getLogger("employee_mgmt")
    root_logger.setLevel(level)

    if root_logger.handlers:
        return root_logger

    formatter = logging.Formatter(_LOG_FORMAT)

    file_handler = RotatingFileHandler(
        target_dir / "app.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(level)
    stream_handler.setFormatter(formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(stream_handler)
    return root_logger
