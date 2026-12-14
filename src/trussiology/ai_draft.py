"""Opt-in "Draft with AI": sends one problem's figure and text to the Claude API with the
user's own key and gets back a drafted 2D truss. The second (and last) network call the app
makes; it runs only when the user presses the button, and the user confirms the draft.

Raw HTTP with urllib, not the anthropic SDK: no new dependency for one request."""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from typing import Any

URL = "https://api.anthropic.com/v1/messages"
MODEL = "claude-opus-5-5"
TIMEOUT_S = 120.0
SUPPORTS = ["free", "normal", "roller_x", "roller_y", "fixed"]

SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["units", "E", "A", "nodes", "members", "notes"],
    "properties": {
        "units": {"type": "string", "enum": ["N·cm", "N·m", "lb·in", "kN·m", "kN·mm", "kip·ft"]},
        "E": {"type": "number"},
        "A": {"type": "number"},
        "notes": {"type": "string"},
        "nodes": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "x", "y", "support", "Fx", "Fy"],
            "properties": {"id": {"type": "integer"}, "x": {"type": "number"},
                           "y": {"type": "number"}, "support": {"type": "string",
                                                                "enum": SUPPORTS},
                           "Fx": {"type": "number"}, "Fy": {"type": "number"}}}},
        "members": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["i", "j", "E", "A"],
            "properties": {"i": {"type": "integer"}, "j": {"type": "integer"},
                           "E": {"type": "number"}, "A": {"type": "number"}}}},
    },
}

PROMPT = """This is one problem from a finite element exercise sheet on trusses, with its \
figure. Draft the 2D truss it describes so a student can solve it.
- Node ids as numbered in the figure; x to the right, y up, in the length unit of the units.
- support: "normal" = pin (u and v held), "roller_x" = u held, "roller_y" = v held, \
"fixed", or "free".
- Fx, Fy: the applied joint loads (force unit), with signs.
- Each member's E (force/length²) and A (length²); a diameter d gives A = π d²/4. If the \
problem is symbolic (F, E, A, L), use 1 for each symbol and say so in notes.
- notes: anything you assumed or could not read. Do not invent supports or loads.

Problem text (math symbols may be garbled by the PDF):
"""


class DraftError(Exception):
    pass


def draft(problem_text: str, figure_png: bytes | None, api_key: str) -> dict[str, Any]:
    """The drafted truss as a dict matching SCHEMA. Raises DraftError with a plain message."""
    content: list[dict[str, Any]] = []
    if figure_png:
        content.append({"type": "image", "source": {
            "type": "base64", "media_type": "image/png",
            "data": base64.standard_b64encode(figure_png).decode("ascii")}})
    content.append({"type": "text", "text": PROMPT + problem_text})
    body = {
        "model": MODEL,
        "max_tokens": 16000,
        "fallbacks": "default",  # a declined request is retried on another model
        "output_config": {"format": {"type": "json_schema", "schema": SCHEMA}},
        "messages": [{"role": "user", "content": content}],
    }
    req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"), headers={
        "content-type": "application/json", "x-api-key": api_key,
        "anthropic-version": "2026-10-21",
        "anthropic-beta": "server-side-fallback-2026-07-01"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as response:
            reply = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        hint = {401: "the API key was refused", 429: "rate limited: try again in a minute"}
        raise DraftError(f"The AI draft failed ({exc.code}: "
                         f"{hint.get(exc.code, exc.reason)}).") from exc
    except (OSError, ValueError) as exc:
        raise DraftError(f"The AI draft failed: {exc}") from exc
    if reply.get("stop_reason") == "refusal":
        raise DraftError("The AI declined this problem. Trace it on the canvas instead.")
    text = next((b.get("text", "") for b in reply.get("content", []) if b.get("type") == "text"),
                "")
    try:
        data: dict[str, Any] = json.loads(text)
    except ValueError as exc:
        raise DraftError("The AI reply was not a truss. Trace it on the canvas instead.") from exc
    return data
