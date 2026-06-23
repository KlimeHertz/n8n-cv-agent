"""
pdf_extractor.py — Extract text from PDF files using pdfplumber.

pdfplumber is preferred over PyMuPDF here because it handles
table-heavy layouts more gracefully.  The extractor iterates
through every page and concatenates text with page separators.
"""

from __future__ import annotations

from pathlib import Path

import pdfplumber

from ..logger import get_logger

log = get_logger(__name__)


def extract_text_from_pdf(file_path: Path) -> str:
    """Return the concatenated text of every page in *file_path*.

    Raises
    ------
    RuntimeError
        If the file cannot be opened or read.
    """
    log.debug("Extracting text from PDF: %s", file_path)
    try:
        pages_text: list[str] = []
        with pdfplumber.open(file_path) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                pages_text.append(text)
                log.debug("  Page %d: %d chars", i + 1, len(text))
        full_text = "\n\n".join(pages_text)
        log.info("PDF extraction complete: %d chars from %d pages",
                 len(full_text), len(pages_text))
        return full_text
    except Exception as exc:
        log.error("Failed to extract PDF text from %s: %s", file_path, exc)
        raise RuntimeError(f"PDF extraction failed: {exc}") from exc
