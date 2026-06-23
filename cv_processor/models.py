"""
models.py — Data models used across the CV processor.

Uses Pydantic v2 for validation and serialisation.  Every JSON
contract (payload, AI response, evaluation report, result) has a
matching model here so that the rest of the code deals with typed
objects instead of raw dicts.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Payload models (input from n8n)
# ---------------------------------------------------------------------------
# n8n writes payload.json as a JSON **array**.  Each element
# represents one attachment and repeats the shared job metadata.
# We parse every element into a ``PayloadItem``, then collapse
# the array into a single ``Payload`` via ``Payload.from_items()``.
# ---------------------------------------------------------------------------

class PayloadItem(BaseModel):
    """A single entry in the payload.json array produced by n8n.

    Field names use camelCase aliases to match the JSON keys
    emitted by n8n.
    """
    job_id: str = Field(alias="jobId")
    sender: str
    subject: str
    job_description: str = Field(alias="jobDescription")
    incoming_dir: str = Field(alias="incomingDir")
    output_dir: str = Field(alias="outputDir")
    file_name: str = Field(alias="fileName")
    mime_type: str = Field(default="", alias="mimeType")
    saved_path: str = Field(alias="savedPath")

    model_config = {"populate_by_name": True}


class AttachmentInfo(BaseModel):
    """Normalised attachment descriptor used inside the pipeline."""
    file_name: str
    saved_path: str


class Payload(BaseModel):
    """Normalised payload assembled from the raw n8n array.

    This is NOT deserialised directly from JSON — it is built by
    ``Payload.from_items()`` so the rest of the codebase can work
    with a single clean object.
    """
    job_id: str
    sender: str
    subject: str
    job_description: str
    attachments: list[AttachmentInfo]
    output_dir: str

    @classmethod
    def from_items(cls, items: list[PayloadItem]) -> "Payload":
        """Build a ``Payload`` from the raw n8n array entries.

        Uses the shared metadata from the first item and collects
        all attachments into a single list.
        """
        if not items:
            raise ValueError("Payload array is empty.")

        first = items[0]
        attachments = [
            AttachmentInfo(file_name=item.file_name, saved_path=item.saved_path)
            for item in items
        ]
        return cls(
            job_id=first.job_id,
            sender=first.sender,
            subject=first.subject,
            job_description=first.job_description,
            output_dir=first.output_dir,
            attachments=attachments,
        )


# ---------------------------------------------------------------------------
# Education / Project sub-models
# ---------------------------------------------------------------------------

class Education(BaseModel):
    degree: str = ""
    institution: str = ""
    year: str = ""


class Project(BaseModel):
    name: str = ""
    description: str = ""
    duration: str = ""
    # --- Fields for the PPTX project header row ---
    job_title: str = ""       # Role held during this project
    client: str = ""          # Client or company name
    from_date: str = ""       # Start date (e.g. "Jan 2023")
    to_date: str = ""         # End date   (e.g. "Dec 2024" or "Present")


# ---------------------------------------------------------------------------
# AI response models
# ---------------------------------------------------------------------------

class CandidateData(BaseModel):
    """Structured candidate profile extracted by the AI."""
    full_name: str = ""
    professional_summary: str = ""
    job_title: str= ""
    total_years_experience: float | None = None
    skills: dict[str, list[str]] = Field(default_factory=dict)
    languages: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    current_location: str = ""
    availability: str = ""
    warnings: list[str] = Field(default_factory=list)


class EvaluationData(BaseModel):
    """AI evaluation of the candidate against the job description."""
    score: int = 0
    verdict: str = ""
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    missing_mandatory_requirements: list[str] = Field(default_factory=list)
    matching_requirements: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    short_explanation: str = ""


class AIResponse(BaseModel):
    """Top-level structured response expected from the OpenAI call."""
    candidate: CandidateData = Field(default_factory=CandidateData)
    evaluation: EvaluationData = Field(default_factory=EvaluationData)


# ---------------------------------------------------------------------------
# Evaluation report (written to disk)
# ---------------------------------------------------------------------------

class EvaluationReport(BaseModel):
    job_id: str
    candidate_name: str
    score: int
    verdict: str
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    missing_mandatory_requirements: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    short_explanation: str = ""


# ---------------------------------------------------------------------------
# Result contract (read by n8n)
# ---------------------------------------------------------------------------
class CandidateResult(BaseModel):
    """Per-candidate entry inside the result.json ``candidates`` array."""
    candidate_name: str
    score: int
    verdict: str
    formatted_resume_path: str
    evaluation_report_path: str
    warnings: list[str] = Field(default_factory=list)


class SuccessResult(BaseModel):
    status: str = "success"
    job_id: str
    reply_subject: str
    reply_html_path: str
    candidates: list[CandidateResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ErrorResult(BaseModel):
    status: str = "error"
    job_id: str
    error_type: str
    error_message: str
    warnings: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Extracted resume text container
# ---------------------------------------------------------------------------

class ExtractedResume(BaseModel):
    """Holds both raw and cleaned text for a single resume file."""
    file_name: str
    file_path: str
    raw_text: str = ""
    cleaned_text: str = ""
    warnings: list[str] = Field(default_factory=list)
