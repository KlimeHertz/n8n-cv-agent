"""
reply_builder.py — Generate a professional HTML email body.

Produces a self-contained HTML snippet that n8n can inject into
the reply email.  Inline CSS is used to maximise compatibility
with email clients.
"""

from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass

from ..logger import get_logger
from ..models import CandidateData, EvaluationData

log = get_logger(__name__)


@dataclass
class CandidateSection:
    """One candidate's data for the reply email."""
    candidate: CandidateData
    evaluation: EvaluationData


def _bullet_list(items: list[str]) -> str:
    """Render a list of strings as HTML <li> elements."""
    if not items:
        return "<li>—</li>"
    return "\n".join(f"<li>{item}</li>" for item in items)


def _score_color(score: int) -> str:
    if score >= 70:
        return "#27ae60"
    if score >= 50:
        return "#f39c12"
    return "#e74c3c"


def _render_candidate_section(section: CandidateSection, index: int) -> str:
    """Render one candidate block as HTML."""
    c = section.candidate
    e = section.evaluation
    color = _score_color(e.score)

    return f"""\
<div style="margin-bottom: 32px; padding-bottom: 24px; border-bottom: 1px solid #ddd;">

<h3 style="margin-bottom: 4px;">Candidate {index}: {c.full_name or "N/A"}</h3>

<table style="width: 100%; border-collapse: collapse; margin-bottom: 16px;">
  <tr>
    <td style="padding: 6px 12px; font-weight: bold; width: 160px;">Match Score</td>
    <td style="padding: 6px 12px;">
      <span style="font-size: 20px; font-weight: bold; color: {color};">{e.score}</span>
      <span style="color: #888;"> / 100</span>
    </td>
  </tr>
  <tr style="background: #f8f9fa;">
    <td style="padding: 6px 12px; font-weight: bold;">Verdict</td>
    <td style="padding: 6px 12px; text-transform: capitalize;">{e.verdict.replace("_", " ")}</td>
  </tr>
</table>

<h4 style="color: #27ae60; margin-bottom: 4px;">Strengths</h4>
<ul style="margin-top: 0;">{_bullet_list(e.strengths)}</ul>

<h4 style="color: #e74c3c; margin-bottom: 4px;">Gaps</h4>
<ul style="margin-top: 0;">{_bullet_list(e.gaps)}</ul>

<p><strong>Summary:</strong> {e.short_explanation or "No summary available."}</p>

</div>
"""


def build_reply_html(
    sections: list[CandidateSection],
    output_path: Path,
) -> Path:
    """Write a styled HTML email body covering all candidates.

    Parameters
    ----------
    sections:
        One ``CandidateSection`` per processed resume.
    output_path:
        Where to write the HTML file.

    Returns
    -------
    Path
        The written file path.
    """
    count = len(sections)
    title = f"Resume Screening Results ({count} candidate{'s' if count != 1 else ''})"

    candidate_blocks = "\n".join(
        _render_candidate_section(s, i + 1)
        for i, s in enumerate(sections)
    )

    html = f"""\
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"></head>
<body style="font-family: Arial, Helvetica, sans-serif; color: #333; line-height: 1.6; max-width: 640px; margin: 0 auto; padding: 20px;">

<h2 style="margin-bottom: 4px;">{title}</h2>
<hr style="border: none; border-top: 2px solid #2c3e50; margin-bottom: 20px;">

{candidate_blocks}

<p style="margin-top: 24px; padding: 12px; background: #eef6ff; border-left: 4px solid #3498db; font-size: 14px;">
  The formatted resumes are attached to this email as PowerPoint files.
</p>

<p style="font-size: 12px; color: #999; margin-top: 30px;">
  This report was generated automatically by the CV Processor.
</p>

</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    log.info("Reply HTML written to %s (%d candidates)", output_path, count)
    return output_path
