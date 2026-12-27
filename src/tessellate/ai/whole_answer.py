"""One whole answer for a route with a clock (`POST /chat`, `core/deadline.py`), read as the model writes it.

Asked for in one piece, an answer the clock cut was lost: "teach me the quadratic equation" came back as "the model
was still writing" with none of what it had written. Read as it comes, the clock waits while words arrive and what was
written stays."""

from __future__ import annotations

from tessellate.ai import answer_trim, prompt_echo, think_limit
from tessellate.ai.ollama_client import OllamaError
from tessellate.core import deadline

#: Put under an answer the clock cut. "Go on" is read as the rest of the turn before (`composer_dialogue`).
CUT = "_The time for this answer ran out here. Say \"go on\" for the rest._"


def written(ollama, model: str, messages: list[dict], mode: str | None = None) -> dict:  # noqa: ANN001
    """{"content", "thinking", "broke"}: the reply, whole sentences only when it was cut; `broke` when the call failed
    partway and not by the clock. Raises OllamaError when no word of an answer came."""
    clock, said, thought, broke = deadline.current(), [], [], False
    try:
        for piece in think_limit.enough(lambda how: ollama.chat_stream(model, messages, how), mode, model):
            if clock is not None:
                clock.heard()
            said.append(piece.get("content_delta") or "")
            thought.append(piece.get("thinking_delta") or "")
    except OllamaError:
        broke = True
    text = "".join(said).strip()
    if not text:
        raise OllamaError("The model stopped before it wrote any of its answer.")
    text = prompt_echo.without(text, str(messages[-1].get("content") or "").rpartition("My question: ")[2]) or prompt_echo.ONLY_ECHO
    cut = clock is not None and bool(clock.ran_out)
    if cut:
        text = f"{answer_trim.to_last_sentence(text)}\n\n{CUT}"
    elif broke:
        text = answer_trim.to_last_sentence(text)
    return {"content": text, "thinking": "".join(thought).strip() or None, "broke": broke and not cut}
