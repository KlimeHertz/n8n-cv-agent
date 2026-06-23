"""
config.py — Central configuration for the CV processor.

Loads settings from environment variables (via .env) and provides
typed defaults. All paths passed at runtime come from payload.json
or CLI args; this module only holds API / behavioural knobs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Try to load a .env file if python-dotenv is installed (optional dependency)
# ---------------------------------------------------------------------------
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv is not required


@dataclass(frozen=True)
class OpenAIConfig:
    """Settings for the OpenAI API."""

    api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o"))
    temperature: float = field(
        default_factory=lambda: float(os.getenv("OPENAI_TEMPERATURE", "0.2"))
    )
    timeout: int = field(
        default_factory=lambda: int(os.getenv("OPENAI_TIMEOUT", "120"))
    )
    reasoning: dict = field(
        default_factory=lambda: os.getenv("REASONING",{"effort": "none"})
    )
    max_tokens: int = field(
        default_factory=lambda: int(os.getenv("OPENAI_MAX_TOKENS", "4096"))
    )

    def validate(self) -> None:
        """Raise if mandatory fields are missing."""
        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY is not set. Export it or add it to .env."
            )


@dataclass(frozen=True)
class ProcessorConfig:
    """Top-level processor behaviour settings."""

    # When True, process only the first valid resume attachment.
    # Set to False to process every attachment in the email.
    process_first_only: bool = field(
        default_factory=lambda: os.getenv("PROCESS_FIRST_ONLY", "true").lower()
        in ("true", "1", "yes")
    )

    # Minimum number of characters an extracted resume must contain
    # before the processor emits a warning.
    min_resume_chars: int = field(
        default_factory=lambda: int(os.getenv("MIN_RESUME_CHARS", "100"))
    )

    openai: OpenAIConfig = field(default_factory=OpenAIConfig)

    def validate(self) -> None:
        self.openai.validate()


# Singleton-style accessor --------------------------------------------------
_config: ProcessorConfig | None = None


def get_config() -> ProcessorConfig:
    """Return (and cache) the global ProcessorConfig."""
    global _config
    if _config is None:
        _config = ProcessorConfig()
    return _config
