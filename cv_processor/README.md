# CV Processor — n8n Resume Automation Pipeline

A modular Python processing layer for a self-hosted CV screening system orchestrated by **n8n**.

## Architecture

```
n8n receives email
  → saves attachments + payload.json to disk
  → calls: python -m cv_processor.processor --job-dir "/data/jobs/job_xxx"
  → Python extracts resume text, calls OpenAI, fills PPTX template
  → Python writes output files (result.json, reply.html, formatted_resume.pptx)
  → n8n reads result.json and sends the reply email with attachments
```

## Project Structure

```
cv_processor/
├── processor.py               # Main entry point (14-step pipeline)
├── config.py                  # Environment-based configuration
├── models.py                  # Pydantic models for all data contracts
├── logger.py                  # Structured logging setup
├── utils.py                   # Text cleaning utilities
├── extractors/
│   ├── pdf_extractor.py       # PDF → text (pdfplumber)
│   ├── docx_extractor.py      # DOCX → text (python-docx)
│   ├── txt_extractor.py       # TXT → text (stdlib)
│   └── extractor_factory.py   # Routes files to correct extractor
├── ai/
│   ├── client.py              # OpenAI SDK wrapper
│   ├── prompts.py             # System + user prompt construction
│   └── response_parser.py     # JSON parsing with fallback
├── pptx_builder/
│   └── resume_pptx_builder.py # PPTX template placeholder replacement
└── output/
    ├── reply_builder.py       # HTML email body generator
    └── result_writer.py       # evaluation_report.json + result.json
```

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env and set OPENAI_API_KEY

# 3. Prepare your PPTX template
# Place it at the path referenced in payload.json (template_path)
# Use placeholders: {{FULL_NAME}}, {{JOB_TITLE}}, {{SUMMARY}},
#   {{SKILLS}}, {{LANGUAGES}}, {{CERTIFICATIONS}}, {{EDUCATION}},
#   {{PROJECT_1}}, {{PROJECT_2}}, ..., {{LOCATION}}, {{AVAILABILITY}},
#   {{YEARS_EXPERIENCE}}
```

## Usage

```bash
python -m cv_processor.processor --job-dir "/data/jobs/job_20260414_123456"
```

## Output Files

After a successful run, the output directory will contain:

| File                       | Purpose                              |
|----------------------------|--------------------------------------|
| `formatted_resume.pptx`   | Resume filled into the PPTX template |
| `evaluation_report.json`  | Score, verdict, strengths, gaps      |
| `reply.html`              | Styled HTML email body for n8n       |
| `result.json`             | Status + paths for n8n to continue   |

## Assumptions

- The `.pptx` template uses `{{PLACEHOLDER}}` syntax in text frames.
- n8n is responsible for email I/O; Python only reads/writes local files.
- The OpenAI model supports `response_format: json_object`.
- Only the first valid resume is processed by default (`PROCESS_FIRST_ONLY=true`).
- Set `PROCESS_FIRST_ONLY=false` to process all attachments (output structure is ready for extension).
