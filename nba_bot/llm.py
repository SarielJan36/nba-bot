"""The one place that talks to Claude. Agents pass a prompt + JSON schema and get a dict back."""
from __future__ import annotations

import json
import logging

import anthropic

from . import config

log = logging.getLogger(__name__)

_client: anthropic.Anthropic | None = None

# Models that support the server-side refusal fallback (Haiku does not).
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1"}


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    return _client


def ask_json(system: str, prompt: str, schema: dict, max_tokens: int = 16000) -> dict:
    """One Claude call with structured JSON output. Raises RuntimeError on refusal/truncation."""
    kwargs = dict(
        model=config.CLAUDE_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": config.CLAUDE_EFFORT, "format": {"type": "json_schema", "schema": schema}},
    )
    if config.CLAUDE_MODEL in _FALLBACK_MODELS:
        # If the model declines on a safety false-positive, the API retries on a fallback model.
        resp = client().beta.messages.create(
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
        )
    else:
        resp = client().messages.create(**kwargs)

    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined the request")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Claude's answer was cut off (max_tokens)")
    text = "".join(b.text for b in resp.content if b.type == "text")
    log.info("claude usage: in=%s out=%s", resp.usage.input_tokens, resp.usage.output_tokens)
    return json.loads(text)
