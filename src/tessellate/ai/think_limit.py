"""How long a model may think on Normal before an answer has begun (INBOX 1997, L-chat-3656).

Measured 2026-12-26 on a 2B model at 12 tokens a second: a notes question spent its whole cap of 2,048 tokens thinking,
163 s, and no answer came. A fast machine finishes well inside the limit; Detailed asks for thinking and keeps all of it."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator

from tessellate.ai import presets

THINK_SECONDS = 20.0
#: All the thinking one answer may take from a model that thinks whatever it is told. Past it the reply is empty, and the
#: caller answers from the notes.
WHOLE_SECONDS = 60.0
#: A list so a test can set the clock.
clock = [time.monotonic]
#: The models that went on thinking when told not to: asked once, never made to begin the same thought again.
_deaf: set[str] = set()


def _until(stream: Iterator[dict], seconds: float) -> Iterator[dict]:
    """The pieces of `stream`, closed when `seconds` pass with thinking and nothing else. Returns whether it was."""
    started, thinking = clock[0](), True
    try:
        for piece in stream:
            thinking = thinking and "thinking_delta" in piece
            if thinking and clock[0]() - started > seconds:
                return True
            yield piece
        return False
    finally:
        if hasattr(stream, "close"):
            stream.close()


def _told_not_to(stream: Iterator[dict], model: str) -> Iterator[dict]:
    """The second asking. A piece of thinking in it names a model that does not listen."""
    for piece in stream:
        if (piece.get("thinking_delta") or "").strip():
            _deaf.add(model)
        yield piece


def enough(ask: Callable[[str | None], Iterator[dict]], mode: str | None, model: str) -> Iterator[dict]:
    """The pieces of `ask(mode)`, asked again without thinking when Normal's or the Guide's passes the limit with nothing
    else begun. A model that thinks all the same is asked once from then on, and stopped at `WHOLE_SECONDS`."""
    how = presets.resolve(mode)
    if how.think is False or how.id == "detailed":
        yield from ask(mode)
    elif model in _deaf:
        yield from _until(ask(mode), WHOLE_SECONDS)
    elif (yield from _until(ask(mode), THINK_SECONDS)):
        yield from _until(_told_not_to(ask(presets.BACKGROUND_MODE), model), WHOLE_SECONDS - THINK_SECONDS)
