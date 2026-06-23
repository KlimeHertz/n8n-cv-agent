"""
docx_extractor.py — Extract text from DOCX files using python-docx.

Iterates through paragraphs and, where present, tables to produce
a complete textual representation of the document.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document  # python-docx

from ..logger import get_logger

log = get_logger(__name__)


def extract_text_from_docx(file_path: Path) -> str:
    """Return all text from paragraphs and table cells in *file_path*."""
    log.debug("Extracting text from DOCX: %s", file_path)
    try:
        doc = Document(str(file_path))
        parts: list[str] = []

        # Paragraphs
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                parts.append(text)

        # Tables (each cell as a separate line)
        for table in doc.tables:
            for row in table.rows:
                row_texts = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_texts:
                    parts.append(" | ".join(row_texts))

        full_text = "\n".join(parts)
        log.info("DOCX extraction complete: %d chars", len(full_text))
        return full_text
    except Exception as exc:
        log.error("Failed to extract DOCX text from %s: %s", file_path, exc)
        raise RuntimeError(f"DOCX extraction failed: {exc}") from exc
