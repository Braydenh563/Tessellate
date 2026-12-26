"""One whole answer for a route with a clock (`POST /chat`, `core/deadline.py`), read as the model writes it.

Asked for in one piece, an answer the clock cut was lost: "teach me the quadratic equation" came back as "the model
was still writing" with none of what it had written. Read as it comes, the clock waits while words arrive and what was
written stays."""

from __future__ import annotations

from tessellate.ai.ollama_client import OllamaError
from tessellate.core import deadline

#: Put under an answer the clock cut. "Go on" is read as the rest of the turn before (`composer_dialogue`).
CUT = "_The time for this answer ran out here. Say \"go on\" for the rest._"


def written(ollama, model: str, messages: list[dict], mode: str | None = None) -> dict:  # noqa: ANN001
    """`ollama.chat`'s {"content", "thinking"}. Raises OllamaError when nothing was written before the call failed."""
    clock = deadline.current()
    if clock is None:
        return ollama.chat(model, messages, mode=mode)
    said, thought = [], []
    try:
        for piece in ollama.chat_stream(model, messages, mode=mode):
            clock.heard()
            said.append(piece.get("content_delta") or "")
            thought.append(piece.get("thinking_delta") or "")
    except OllamaError:
        if not (clock.ran_out and "".join(said).strip()):
            raise
    text = "".join(said).strip()
    if clock.ran_out and not text:
        raise OllamaError("The time for this answer ran out before the model wrote any of it.")
    return {"content": f"{text}\n\n{CUT}" if clock.ran_out else text, "thinking": "".join(thought).strip() or None}
