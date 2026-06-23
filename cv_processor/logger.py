"""
logger.py — Structured logging configuration.

Provides a pre-configured logger that writes human-readable,
timestamped messages to both stderr and an optional log file.

All sub-modules call ``get_logger(__name__)`` which returns a child
logger (e.g. ``cv_processor.extractors.pdf_extractor``).  Handlers
are attached ONLY to the root ``cv_processor`` logger; children
propagate to it automatically.  This avoids duplicate log lines.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# Name of the top-level package logger.  All child loggers created
# with ``get_logger(__name__)`` sit under this namespace.
_ROOT_LOGGER_NAME = "cv_processor"
_initialised = False


def _init_root_logger(
    level: int = logging.DEBUG,
    log_file: Path | None = None,
) -> None:
    """Attach handlers to the root package logger (once only)."""
    global _initialised
    if _initialised:
        return
    _initialised = True

    root = logging.getLogger(_ROOT_LOGGER_NAME)
    root.setLevel(level)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler (stderr)
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(level)
    console.setFormatter(formatter)
    root.addHandler(console)

    # Optional file handler
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(str(log_file), encoding="utf-8")
        fh.setLevel(level)
        fh.setFormatter(formatter)
        root.addHandler(fh)


def get_logger(
    name: str = _ROOT_LOGGER_NAME,
    level: int = logging.DEBUG,
    log_file: Path | None = None,
) -> logging.Logger:
    """Return a logger under the ``cv_processor`` namespace.

    The first call initialises the root logger with handlers.
    Subsequent calls (from sub-modules) simply return a child logger
    that propagates to the already-configured root — no extra
    handlers are added, so each message is printed exactly once.
    """
    _init_root_logger(level=level, log_file=log_file)
    return logging.getLogger(name)
