"""
result_writer.py — Write evaluation_report.json and result.json to disk.

These two files are the main outputs consumed by n8n to continue
the workflow (result.json) and to attach to the reply email
(evaluation_report.json).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..logger import get_logger
from ..models import (
    AIResponse,
    CandidateResult,
    ErrorResult,
    EvaluationReport,
    SuccessResult,
)

log = get_logger(__name__)


def _write_json(path: Path, data: dict) -> Path:
    """Serialise *data* to *path* with pretty-printing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("Wrote JSON: %s", path)
    return path


def _safe_filename(name: str) -> str:
    """Convert a candidate name into a filesystem-safe string."""
    safe = re.sub(r"[^\w\s-]", "", name).strip()
    safe = re.sub(r"[\s]+", "_", safe)
    return safe or "unknown"


# ------------------------------------------------------------------
# Per-candidate evaluation report
# ------------------------------------------------------------------

def write_evaluation_report(
    job_id: str,
    ai_response: AIResponse,
    output_dir: Path,
    suffix: str = "",
) -> Path:
    """Create an evaluation report JSON for one candidate.

    Parameters
    ----------
    suffix:
        Appended to the filename to disambiguate when there are
        multiple candidates, e.g. ``evaluation_report_John_Doe.json``.
        If empty, writes ``evaluation_report.json``.
    """
    report = EvaluationReport(
        job_id=job_id,
        candidate_name=ai_response.candidate.full_name,
        score=ai_response.evaluation.score,
        verdict=ai_response.evaluation.verdict,
        strengths=ai_response.evaluation.strengths,
        gaps=ai_response.evaluation.gaps,
        missing_mandatory_requirements=ai_response.evaluation.missing_mandatory_requirements,
        risk_flags=ai_response.evaluation.risk_flags,
        short_explanation=ai_response.evaluation.short_explanation,
    )
    filename = f"evaluation_report_{suffix}.json" if suffix else "evaluation_report.json"
    path = output_dir / filename
    return _write_json(path, report.model_dump())


# ------------------------------------------------------------------
# Combined success result.json (multiple candidates)
# ------------------------------------------------------------------

def write_success_result(
    job_id: str,
    subject: str,
    output_dir: Path,
    candidate_entries: list[CandidateResult],
    warnings: list[str] | None = None,
) -> Path:
    """Create a success ``result.json`` listing all processed candidates."""
    names = [c.candidate_name for c in candidate_entries]
    reply_subject = f"Resumes processed — {', '.join(names)} — {subject}"

    result = SuccessResult(
        job_id=job_id,
        reply_subject=reply_subject,
        reply_html_path=str(output_dir / "reply.html"),
        candidates=candidate_entries,
        warnings=warnings or [],
    )
    path = output_dir / "result.json"
    return _write_json(path, result.model_dump())


# ------------------------------------------------------------------
# Error result.json
# ------------------------------------------------------------------

def write_error_result(
    job_id: str,
    error_type: str,
    error_message: str,
    output_dir: Path,
    warnings: list[str] | None = None,
) -> Path:
    """Create an error ``result.json`` in *output_dir*."""
    result = ErrorResult(
        job_id=job_id,
        error_type=error_type,
        error_message=error_message,
        warnings=warnings or [],
    )
    path = output_dir / "result.json"
    return _write_json(path, result.model_dump())
