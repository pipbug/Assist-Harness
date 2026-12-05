"""Detect repeated tool calls within one turn, and the spoken give-up reply.

Small models sometimes call the same tool with the same arguments until the
iteration cap. The agent skips a repeat and returns REPEATED_CALL_RESULT so the
model answers from the result it already has.

Kept free of Home Assistant imports so the helpers can be unit-tested alone.
"""

from __future__ import annotations

import json
from typing import Any

REPEATED_CALL_RESULT = (
    "Already called with these arguments in this request. "
    "Use the earlier result. If it does not answer the question, "
    "reply: I couldn't find that."
)

# Spoken when the tool loop hits max_iterations; the detail goes to the log
MAX_ITERATIONS_REPLY = "Sorry, I couldn't work that out."


def _normalize(value: Any) -> Any:
    """Case and surrounding whitespace in strings do not make a call new."""
    if isinstance(value, str):
        return value.strip().casefold()
    if isinstance(value, dict):
        return {str(key): _normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    return value


def call_signature(name: str | None, arguments: Any) -> str:
    """Stable key for a tool call; argument order does not matter."""
    return json.dumps(
        [name or "", _normalize(arguments if arguments is not None else {})],
        sort_keys=True,
        default=str,
    )
