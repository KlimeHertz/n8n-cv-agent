"""
utils.py — Shared helper utilities.

Contains text-cleaning functions used by the extractors and
the prompt builder.
"""

from __future__ import annotations

import re
import unicodedata


def normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace to single spaces, strip edges."""
    return re.sub(r"[ \t]+", " ", text).strip()


def normalize_newlines(text: str) -> str:
    """Replace 3+ consecutive blank lines with exactly two newlines."""
    return re.sub(r"\n{3,}", "\n\n", text)


def strip_control_chars(text: str) -> str:
    """Remove non-printable control characters except common whitespace."""
    return "".join(
        ch for ch in text
        if ch in ("\n", "\r", "\t") or not unicodedata.category(ch).startswith("C")
    )


def clean_text(raw: str) -> str:
    """Full cleaning pipeline for extracted resume text.

    1. Strip control characters
    2. Normalize whitespace inside each line
    3. Collapse excessive blank lines
    4. Final strip
    """
    text = strip_control_chars(raw)
    # Normalize each line individually to preserve paragraph breaks
    lines = text.splitlines()
    lines = [normalize_whitespace(line) for line in lines]
    text = "\n".join(lines)
    text = normalize_newlines(text)
    return text.strip()
