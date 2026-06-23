"""
extractor_factory.py — Route resume files to the correct extractor.

Centralises file-type detection so that adding a new format only
requires registering one more entry in ``_EXTRACTORS``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from ..extractors.pdf_extractor import extract_text_from_pdf
from ..extractors.docx_extractor import extract_text_from_docx
from ..extractors.txt_extractor import extract_text_from_txt
from ..logger import get_logger

log = get_logger(__name__)

# Maps lowercase extension (with dot) → extractor function.
_EXTRACTORS: dict[str, Callable[[Path], str]] = {
    ".pdf": extract_text_from_pdf,
    ".docx": extract_text_from_docx,
    ".txt": extract_text_from_txt,
}

SUPPORTED_EXTENSIONS: set[str] = set(_EXTRACTORS.keys())


def is_supported(file_path: Path) -> bool:
    """Return True if the file extension has a registered extractor."""
    return file_path.suffix.lower() in _EXTRACTORS


def extract_text(file_path: Path) -> str:
    """Detect file type and delegate to the appropriate extractor.

    Raises
    ------
    ValueError
        If the file extension is not supported.
    RuntimeError
        If the underlying extractor fails.
    """
    ext = file_path.suffix.lower()
    extractor = _EXTRACTORS.get(ext)
    if extractor is None:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(
            f"Unsupported file type '{ext}'. Supported: {supported}"
        )
    log.info("Using extractor for '%s' on file: %s", ext, file_path.name)
    return extractor(file_path)
