"""The one place that talks to Claude: through the Claude Code CLI (`claude -p`), so usage
counts against Sariel's Claude subscription instead of a paid API key.

On the server the CLI reads CLAUDE_CODE_OAUTH_TOKEN (create it once with `claude setup-token`).
Same approach as the job-agent project."""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import config

log = logging.getLogger(__name__)


class ClaudeError(RuntimeError):
    pass


def ask_json(system: str, prompt: str, schema: dict, timeout: int = 300) -> dict:
    """One headless Claude call (no tools) that must return JSON matching `schema`."""
    exe = shutil.which("claude")
    if not exe:
        raise ClaudeError("Claude Code CLI not found. Install: npm install -g @anthropic-ai/claude-code")
    # Run from an empty folder so no project CLAUDE.md leaks into the prompt.
    with tempfile.TemporaryDirectory() as cwd:
        # The system prompt goes through a file: on Windows, claude.cmd cuts
        # multi-line command-line arguments at the first newline.
        system_file = Path(cwd) / "system.txt"
        system_file.write_text(system, encoding="utf-8")
        cmd = [exe, "-p", "--output-format", "json", "--json-schema", json.dumps(schema),
               "--system-prompt-file", str(system_file), "--model", config.CLAUDE_MODEL,
               "--effort", config.CLAUDE_EFFORT, "--max-turns", "3",
               "--no-session-persistence", "--tools", ""]
        proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                              cwd=cwd, timeout=timeout)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise ClaudeError(f"unexpected CLI output: {(proc.stdout or proc.stderr)[:300]}")
    if out.get("is_error"):
        msg = str(out.get("result", ""))
        if "authenticate" in msg.lower() or "login" in msg.lower():
            msg += "  ->  run `claude setup-token` and set CLAUDE_CODE_OAUTH_TOKEN"
        raise ClaudeError(msg[:400])
    if isinstance(out.get("structured_output"), dict):
        return out["structured_output"]
    # Fallback: pull the JSON object out of the text result.
    text = str(out.get("result", ""))
    start, end = text.find("{"), text.rfind("}")
    if start == -1:
        raise ClaudeError(f"no JSON in result: {text[:200]}")
    return json.loads(text[start:end + 1])
