"""
client.py — Thin wrapper around the OpenAI Python SDK.

Responsible only for sending messages and returning the raw
response content.  Prompt construction lives in prompts.py;
response parsing lives in response_parser.py.
"""

from __future__ import annotations

from openai import OpenAI

from ..config import OpenAIConfig
from ..logger import get_logger

log = get_logger(__name__)


class AIClient:
    """Manages a single OpenAI client and exposes a ``complete`` helper."""

    def __init__(self, config: OpenAIConfig) -> None:
        config.validate()
        self._config = config
        self._client = OpenAI(
            api_key=config.api_key,
            timeout=float(config.timeout),
        )
        log.info(
            "AIClient initialised (model=%s, temperature=%.2f, timeout=%ds)",
            config.model,
            config.temperature,
            config.timeout,
        )

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Send a chat completion request and return the assistant text.

        Raises
        ------
        RuntimeError
            On API errors or empty responses.
        """
        log.debug("Sending chat completion request (%d + %d chars)",
                  len(system_prompt), len(user_prompt))
        try:
            response = self._client.responses.create(
                model=self._config.model,
                temperature=self._config.temperature,
                reasoning={"effort": "none"},
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ]
            )
            content = response.output_text
            if not content:
                raise RuntimeError("OpenAI returned an empty response.")
            log.info("Received AI response %s", content)
            return content
        except Exception as exc:
            log.error("OpenAI API call failed: %s", exc)
            raise RuntimeError(f"OpenAI API error: {exc}") from exc
