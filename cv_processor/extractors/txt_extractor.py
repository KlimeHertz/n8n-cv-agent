"""
txt_extractor.py — Extract text from plain-text resume files.

Tries UTF-8 first, then falls back to latin-1 to handle a wide
range of encodings without crashing.
"""

from __future__ import annotations

from pathlib import Path

from ..logger import get_logger

log = get_logger(__name__)


def extract_text_from_txt(file_path: Path) -> str:
    """Read and return the full text content of *file_path*."""
    log.debug("Extracting text from TXT: %s", file_path)
    try:
        try:
            text = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            log.warning("UTF-8 decode failed for %s, falling back to latin-1", file_path)
            text = file_path.read_text(encoding="latin-1")
        log.info("TXT extraction complete: %d chars", len(text))
        return text
    except Exception as exc:
        log.error("Failed to read TXT file %s: %s", file_path, exc)
        raise RuntimeError(f"TXT extraction failed: {exc}") from exc
