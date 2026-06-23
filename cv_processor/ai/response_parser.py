"""
response_parser.py — Parse and validate the JSON returned by OpenAI.

Converts the raw JSON string into a validated ``AIResponse`` model.
If the JSON is malformed or missing fields, the parser logs warnings
and fills defaults so the pipeline can continue gracefully.
"""

from __future__ import annotations

import json
import re

from ..logger import get_logger
from ..models import AIResponse

log = get_logger(__name__)


def _strip_markdown_fences(text: str) -> str:
    """Remove ```json ... ``` wrappers if present."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_ai_response(raw_json: str) -> AIResponse:
    """Parse *raw_json* into a validated :class:`AIResponse`.

    Returns a default-filled ``AIResponse`` (with warnings) if the
    JSON is invalid rather than crashing the whole pipeline.
    """
    cleaned = _strip_markdown_fences(raw_json)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        log.error("AI response is not valid JSON: %s", exc)
        log.debug("Raw response:\n%s", raw_json[:2000])
        resp = AIResponse()
        resp.candidate.warnings.append(f"AI returned invalid JSON: {exc}")
        return resp

    try:
        response = AIResponse.model_validate(data)
        log.info("AI response parsed successfully (candidate=%s, score=%d)",
                 response.candidate.full_name or "<unknown>",
                 response.evaluation.score)
        return response
    except Exception as exc:
        log.warning("AI response validation issue: %s — using partial data", exc)
        # Attempt partial construction
        try:
            response = AIResponse.model_validate(data)
        except Exception:
            response = AIResponse()
            response.candidate.warnings.append(
                f"AI response could not be fully validated: {exc}"
            )
        return response
