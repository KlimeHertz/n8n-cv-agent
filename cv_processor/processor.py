"""
processor.py — Main entry point for the CV automation pipeline.

Usage:
    python -m cv_processor.processor --job-dir "/data/jobs/job_20260414_123456"

Processing flow:
    1.  Parse --job-dir CLI argument
    2.  Load payload.json
    3.  Validate payload
    4.  Ensure the output directory exists
    5.  Loop through attachments
    6.  Extract text from each resume
    7.  Build the AI prompt for each resume
    8.  Call OpenAI
    9.  Parse the structured response
    10. Generate the formatted .pptx resume
    11. Generate evaluation_report.json
    12. Generate reply.html
    13. Generate result.json
    14. On fatal error → write an error result.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# -- internal modules -------------------------------------------------------
from .config import get_config
from .logger import get_logger
from .models import AIResponse, AttachmentInfo, CandidateResult, ExtractedResume, Payload, PayloadItem
from .utils import clean_text
from .extractors.extractor_factory import extract_text, is_supported
from .ai.client import AIClient
from .ai.prompts import SYSTEM_PROMPT, build_user_prompt
from .ai.response_parser import parse_ai_response
from .pptx_builder.resume_pptx_builder import fill_template
from .output.reply_builder import build_reply_html, CandidateSection
from .output.result_writer import (
    write_error_result,
    write_evaluation_report,
    write_success_result,
)

log = get_logger("cv_processor")


# ---------------------------------------------------------------------------
# Step helpers
# ---------------------------------------------------------------------------

def _load_payload(job_dir: Path) -> Payload:
    """Step 2 — read the n8n payload array and normalise it.

    The payload.json is a JSON **array** where each element is one
    attachment sharing the same job metadata.  We parse every element
    into a ``PayloadItem`` then collapse them into a single ``Payload``.
    """
    payload_path = job_dir / "payload.json"
    if not payload_path.exists():
        raise FileNotFoundError(f"payload.json not found in {job_dir}")

    raw = payload_path.read_text(encoding="utf-8")
    import json as _json
    data = _json.loads(raw)

    # Normalise: if n8n ever writes a single object instead of an
    # array, wrap it so the rest of the code stays uniform.
    if isinstance(data, dict):
        data = [data]

    items = [PayloadItem.model_validate(item) for item in data]
    payload = Payload.from_items(items)
    log.info("Payload loaded: job_id=%s, %d attachment(s)",
             payload.job_id, len(payload.attachments))
    return payload


def _validate_payload(payload: Payload) -> list[str]:
    """Step 3 — run validation checks, return a list of warnings."""
    warnings: list[str] = []

    if not payload.job_description.strip():
        raise ValueError("Job description is empty.")

    if not payload.attachments:
        raise ValueError("No attachments listed in payload.")

    for att in payload.attachments:
        p = Path(att.saved_path)
        if not p.exists():
            warnings.append(f"Attachment file not found: {att.saved_path}")
        elif not is_supported(p):
            warnings.append(f"Unsupported file type: {att.file_name}")

    return warnings


def _extract_resume(attachment: AttachmentInfo, min_chars: int) -> ExtractedResume:
    """Step 6 — extract and clean text from a single resume file."""
    file_path = Path(attachment.saved_path)
    result = ExtractedResume(
        file_name=attachment.file_name,
        file_path=attachment.saved_path,
    )

    if not file_path.exists():
        result.warnings.append(f"File not found: {file_path}")
        return result

    if not is_supported(file_path):
        result.warnings.append(f"Unsupported file type: {file_path.suffix}")
        return result

    try:
        raw = extract_text(file_path)
        cleaned = clean_text(raw)
        result.raw_text = raw
        result.cleaned_text = cleaned

        if len(cleaned) < min_chars:
            msg = (
                f"Extracted text is very short ({len(cleaned)} chars). "
                "The resume may be image-based or corrupted."
            )
            result.warnings.append(msg)
            log.warning(msg)
    except Exception as exc:
        result.warnings.append(f"Extraction failed: {exc}")
        log.error("Extraction error for %s: %s", attachment.file_name, exc)

    return result


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def process(job_dir: Path) -> None:
    """Execute the full CV processing pipeline for ALL resumes.

    Steps 7–11 run once per resume.  Step 12–13 produce combined
    outputs (one reply.html, one result.json) covering every
    candidate.  Fatal errors are caught at the top level so that
    an error result.json is always written for n8n.
    """
    config = get_config()
    config.validate()

    # Defaults used when we fail before loading the payload
    job_id = job_dir.name
    output_dir = job_dir / "output"
    all_warnings: list[str] = []

    try:
        # -- Step 2: Load payload ------------------------------------------------
        log.info("=== Step 2: Loading payload ===")
        payload = _load_payload(job_dir)
        job_id = payload.job_id
        output_dir = Path(payload.output_dir)

        # -- Step 3: Validate ----------------------------------------------------
        log.info("=== Step 3: Validating payload ===")
        all_warnings.extend(_validate_payload(payload))

        # -- Step 4: Ensure output dir -------------------------------------------
        log.info("=== Step 4: Ensuring output directory ===")
        output_dir.mkdir(parents=True, exist_ok=True)

        # -- Step 5–6: Extract ALL resumes ---------------------------------------
        log.info("=== Steps 5-6: Extracting resume text ===")
        extracted_resumes: list[ExtractedResume] = []
        for att in payload.attachments:
            resume = _extract_resume(att, config.min_resume_chars)
            extracted_resumes.append(resume)
            all_warnings.extend(resume.warnings)

        valid_resumes = [r for r in extracted_resumes if r.cleaned_text.strip()]
        if not valid_resumes:
            raise ValueError(
                "No valid text could be extracted from any attachment."
            )
        log.info("Found %d valid resume(s) out of %d attachment(s)",
                 len(valid_resumes), len(extracted_resumes))

        # Build a lookup of .pptx files in output_dir so we can match
        # each resume to its template (n8n names them identically).
        pptx_files = {p.stem: p for p in output_dir.glob("*.pptx")}
        log.info("PPTX templates in output dir: %s",
                 list(pptx_files.keys()) or "(none)")

        # -- Initialise the AI client once for all resumes -----------------------
        ai_client = AIClient(config.openai)

        # Accumulators for the combined outputs
        candidate_results: list[CandidateResult] = []
        reply_sections: list[CandidateSection] = []

        # -- Steps 7–11: Process EACH resume -------------------------------------
        for idx, resume in enumerate(valid_resumes, start=1):
            resume_stem = Path(resume.file_name).stem
            log.info("--- Processing resume %d/%d: %s ---",
                     idx, len(valid_resumes), resume.file_name)

            # Step 7: Build AI prompt
            log.info("  Step 7: Building AI prompt")
            user_prompt = build_user_prompt(
                resume_text=resume.cleaned_text,
                job_description=payload.job_description,
            )

            # Step 8: Call OpenAI
            log.info("  Step 8: Calling OpenAI")
            try:
                raw_response = ai_client.complete(SYSTEM_PROMPT, user_prompt)
            except Exception as exc:
                msg = f"OpenAI call failed for {resume.file_name}: {exc}"
                log.error(msg)
                all_warnings.append(msg)
                continue  # skip this resume, proceed to next

            # Step 9: Parse response
            log.info("  Step 9: Parsing AI response")
            ai_response = parse_ai_response(raw_response)
            all_warnings.extend(ai_response.candidate.warnings)

            candidate_name = ai_response.candidate.full_name or resume_stem
            safe_name = _safe_candidate_name(candidate_name)

            # Step 10: Fill PPTX template
            log.info("  Step 10: Filling PPTX template")
            pptx_path: Path | None = None

            # Try exact stem match first, then partial match
            if resume_stem in pptx_files:
                pptx_path = pptx_files[resume_stem]
            else:
                # Fuzzy match: look for a pptx whose stem contains the
                # resume stem or vice-versa (handles minor name diffs)
                for stem, path in pptx_files.items():
                    if resume_stem in stem or stem in resume_stem:
                        pptx_path = path
                        break

            if pptx_path is not None:
                fill_template(pptx_path=pptx_path, candidate=ai_response.candidate)
            else:
                msg = (
                    f"No matching .pptx template found for {resume.file_name} "
                    f"(looked for stem '{resume_stem}' in {list(pptx_files.keys())})"
                )
                log.warning(msg)
                all_warnings.append(msg)

            # Step 11: Write per-candidate evaluation report
            log.info("  Step 11: Writing evaluation report")
            eval_path = write_evaluation_report(
                job_id=job_id,
                ai_response=ai_response,
                output_dir=output_dir,
                suffix=safe_name,
            )

            # Collect results for the combined outputs
            candidate_results.append(CandidateResult(
                candidate_name=candidate_name,
                score=ai_response.evaluation.score,
                verdict=ai_response.evaluation.verdict,
                formatted_resume_path=str(pptx_path) if pptx_path else "",
                evaluation_report_path=str(eval_path),
                warnings=ai_response.candidate.warnings,
            ))
            reply_sections.append(CandidateSection(
                candidate=ai_response.candidate,
                evaluation=ai_response.evaluation,
            ))

        # -- Step 12: Generate combined reply HTML --------------------------------
        log.info("=== Step 12: Generating reply HTML (%d candidates) ===",
                 len(reply_sections))
        if reply_sections:
            build_reply_html(
                sections=reply_sections,
                output_path=output_dir / "reply.html",
            )

        # -- Step 13: Write combined result.json ----------------------------------
        log.info("=== Step 13: Writing result.json ===")
        write_success_result(
            job_id=job_id,
            subject=payload.subject,
            output_dir=output_dir,
            candidate_entries=candidate_results,
            warnings=all_warnings,
        )

        log.info("=== Pipeline complete (SUCCESS) — %d candidate(s) processed ===",
                 len(candidate_results))

    except Exception as exc:
        # -- Step 14: Fatal error handling ----------------------------------------
        log.exception("Pipeline failed: %s", exc)
        error_type = type(exc).__name__.upper()
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            write_error_result(
                job_id=job_id,
                error_type=error_type,
                error_message=str(exc),
                output_dir=output_dir,
                warnings=all_warnings,
            )
            log.info("Error result.json written to %s", output_dir / "result.json")
        except Exception as write_exc:
            log.critical("Could not write error result.json: %s", write_exc)
        sys.exit(1)


def _safe_candidate_name(name: str) -> str:
    """Convert a candidate name to a filesystem-safe string."""
    import re
    safe = re.sub(r"[^\w\s-]", "", name).strip()
    safe = re.sub(r"[\s]+", "_", safe)
    return safe or "unknown"


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Parse CLI arguments and launch the pipeline."""
    parser = argparse.ArgumentParser(
        description="CV Processor — resume extraction, AI analysis, and PPTX generation",
    )
    parser.add_argument(
        "--job-dir",
        required=True,
        type=Path,
        help="Path to the job directory containing payload.json",
    )
    args = parser.parse_args()

    job_dir = args.job_dir.resolve()
    if not job_dir.is_dir():
        log.error("Job directory does not exist: %s", job_dir)
        sys.exit(1)

    log.info("Starting CV Processor — job directory: %s", job_dir)
    process(job_dir)


if __name__ == "__main__":
    main()
