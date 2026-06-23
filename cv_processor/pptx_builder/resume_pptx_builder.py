"""
resume_pptx_builder.py — Fill a .pptx template with candidate data.

Opens the template, walks every text frame on every slide, and
replaces ``{{PLACEHOLDER}}`` tokens with the corresponding values
from the ``CandidateData`` model.

Template placeholder conventions
---------------------------------
**Project header row** (one per project, inside the same slide zone):

    {{JOB_TITLE_1}} – {{CLIENT_1}}
    {{FROM_DATE_1}} – {{TO_DATE_1}} | {{DURATION_1}}

**Project description zone:**

    {{PROJECT_1}}

**Skills** — grouped by category:

    {{SKILLS}}  →  "Database : PostgreSQL, Oracle, MySQL
                    Framework : Spring Boot, Hibernate"

Other placeholders:

    {{FULL_NAME}}, {{JOB_TITLE}}, {{SUMMARY}}, {{LANGUAGES}},
    {{CERTIFICATIONS}}, {{EDUCATION}}, {{LOCATION}},
    {{AVAILABILITY}}, {{YEARS_EXPERIENCE}}

Design notes
-------------
* If a placeholder has no data the token is replaced with an empty
  string so the slide looks clean rather than showing raw tags.
* Multi-line values (e.g. education, grouped skills) are joined with
  newlines so they render as separate lines inside the text box.
* Projects use numbered placeholders up to ``_MAX_PROJECTS``.
"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation  # python-pptx

from ..logger import get_logger
from ..models import CandidateData

log = get_logger(__name__)

# Maximum number of project placeholders to attempt replacing.
_MAX_PROJECTS = 10


# ---------------------------------------------------------------------------
# Skills formatting
# ---------------------------------------------------------------------------

def _format_grouped_skills(skills: dict[str, list[str]]) -> str:
    """Render grouped skills as multi-line text.

    Example output::

        Database : PostgreSQL, Oracle, MySQL
        Framework : Spring Boot, Hibernate
        Cloud : AWS, Azure
    """
    if not skills:
        return ""
    lines: list[str] = []
    for category, items in skills.items():
        if items:
            lines.append(f"{category} : {', '.join(items)}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Build the full replacement map
# ---------------------------------------------------------------------------

def _build_replacements(candidate: CandidateData) -> dict[str, str]:
    """Create a mapping from placeholder tag → replacement string."""
    replacements: dict[str, str] = {
        "{{FULL_NAME}}": candidate.full_name,
        "{{JOB_TITLE}}": candidate.job_title,
        "{{SUMMARY}}": candidate.professional_summary,
        "{{SKILLS}}": _format_grouped_skills(candidate.skills),
        "{{LANGUAGES}}": ", ".join(candidate.languages) if candidate.languages else "",
        "{{CERTIFICATIONS}}": "\n".join(candidate.certifications) if candidate.certifications else "",
        "{{LOCATION}}": candidate.current_location,
        "{{AVAILABILITY}}": candidate.availability,
        "{{YEARS_EXPERIENCE}}": (
            str(candidate.total_years_experience)
            if candidate.total_years_experience is not None
            else ""
        ),
    }

    # Education — one entry per line
    edu_lines: list[str] = []
    for edu in candidate.education:
        parts = [p for p in [edu.degree, edu.institution, edu.year] if p]
        if parts:
            edu_lines.append(" — ".join(parts))
    replacements["{{EDUCATION}}"] = "\n".join(edu_lines)

    # -----------------------------------------------------------------
    # Projects — numbered placeholders
    #
    # Template layout per project:
    #   Header zone:  {{JOB_TITLE_N}} – {{CLIENT_N}}
    #                 {{FROM_DATE_N}} – {{TO_DATE_N}} | {{DURATION_N}}
    #   Body zone:    {{PROJECT_N}}   (description text)
    # -----------------------------------------------------------------
    for i in range(_MAX_PROJECTS):
        n = i + 1  # 1-based index
        if i < len(candidate.projects):
            proj = candidate.projects[i]

            # Header placeholders
            replacements[f"{{{{JOB_TITLE_{n}}}}}"] = proj.job_title
            replacements[f"{{{{CLIENT_{n}}}}}"] = proj.client
            replacements[f"{{{{FROM_DATE_{n}}}}}"] = proj.from_date
            replacements[f"{{{{TO_DATE_{n}}}}}"] = proj.to_date
            replacements[f"{{{{DURATION_{n}}}}}"] = proj.duration

            # Body placeholder — project description + technologies
            body_parts: list[str] = []
            if proj.description:
                body_parts.append(proj.description)
            replacements[f"{{{{PROJECT_{n}}}}}"] = "\n".join(body_parts)
        else:
            # No project at this index — clear all related placeholders
            replacements[f"{{{{JOB_TITLE_{n}}}}}"] = ""
            replacements[f"{{{{CLIENT_{n}}}}}"] = ""
            replacements[f"{{{{FROM_DATE_{n}}}}}"] = ""
            replacements[f"{{{{TO_DATE_{n}}}}}"] = ""
            replacements[f"{{{{DURATION_{n}}}}}"] = ""
            replacements[f"{{{{PROJECT_{n}}}}}"] = ""

    return replacements


# ---------------------------------------------------------------------------
# Text-frame replacement engine
# ---------------------------------------------------------------------------

def _replace_in_text_frame(text_frame, replacements: dict[str, str]) -> int:
    """Walk paragraphs → runs inside *text_frame* and apply replacements.

    Handles two cases:
    1. The placeholder sits entirely inside a single run.
    2. The placeholder is split across multiple runs (common when
       templates are hand-edited in PowerPoint).

    Returns the number of replacements made.
    """
    count = 0
    for paragraph in text_frame.paragraphs:
        # --- Pass 1: replacements within individual runs ---
        for run in paragraph.runs:
            for tag, value in replacements.items():
                if tag in run.text:
                    run.text = run.text.replace(tag, value)
                    count += 1

        # --- Pass 2: cross-run placeholders ---
        full_text = "".join(run.text for run in paragraph.runs)
        for tag, value in replacements.items():
            if tag in full_text:
                # Check it wasn't already handled in Pass 1
                current = "".join(run.text for run in paragraph.runs)
                if tag in current:
                    # Tag spans multiple runs — merge into first run
                    if paragraph.runs:
                        paragraph.runs[0].text = current.replace(tag, value)
                        for run in paragraph.runs[1:]:
                            run.text = ""
                        count += 1
    return count


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _process_shape(shape, replacements: dict[str, str]) -> int:
    """Process a single shape — recurse into groups, tables, text frames.

    Returns the total number of replacements made.
    """
    count = 0

    # --- Group shapes: recurse into children ---
    if shape.shape_type == 6:  # MSO_SHAPE_TYPE.GROUP
        # python-pptx exposes group children via shape.shapes
        try:
            for child in shape.shapes:
                count += _process_shape(child, replacements)
        except Exception:
            # Fallback: walk the XML directly for older python-pptx
            count += _replace_in_xml_element(shape._element, replacements)
        return count

    # --- Text frames (regular shapes) ---
    if shape.has_text_frame:
        count += _replace_in_text_frame(shape.text_frame, replacements)

    # --- Table cells ---
    if shape.has_table:
        for row in shape.table.rows:
            for cell in row.cells:
                count += _replace_in_text_frame(cell.text_frame, replacements)

    return count


def _replace_in_xml_element(element, replacements: dict[str, str]) -> int:
    """Walk raw XML ``<a:t>`` nodes and apply replacements.

    This is the nuclear option for shapes whose children are not
    exposed by the python-pptx API (some group layouts).
    """
    from lxml import etree
    ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
    count = 0
    for t_node in element.findall('.//a:t', ns):
        if t_node.text:
            for tag, value in replacements.items():
                if tag in t_node.text:
                    t_node.text = t_node.text.replace(tag, value)
                    count += 1
                    log.debug("XML-level replacement: %s", tag)
    return count


def fill_template(
    pptx_path: Path,
    candidate: CandidateData,
) -> Path:
    """Open *pptx_path* in-place, replace placeholders, and save.

    n8n has already copied the template into the output directory
    with the candidate's name, so we simply open it, fill the
    placeholders, and overwrite the same file.

    Handles:
    * Regular text frames
    * Table cells
    * Group shapes (recursive descent + XML fallback)

    Returns
    -------
    Path
        The path to the written file (same as *pptx_path*).

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    """
    if not pptx_path.exists():
        raise FileNotFoundError(f"PPTX file not found: {pptx_path}")

    log.info("Opening PPTX for in-place editing: %s", pptx_path)
    prs = Presentation(str(pptx_path))
    replacements = _build_replacements(candidate)
    total_replaced = 0

    for slide_idx, slide in enumerate(prs.slides):
        for shape in slide.shapes:
            total_replaced += _process_shape(shape, replacements)

    prs.save(str(pptx_path))
    log.info(
        "PPTX saved to %s (%d placeholder replacements across %d slides)",
        pptx_path,
        total_replaced,
        len(prs.slides),
    )
    return pptx_path
