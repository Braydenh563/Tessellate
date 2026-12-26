"""How long a model may think on Normal before an answer has begun (INBOX 1997, L-chat-3656).

Measured 2026-12-26 on a 2B model at 12 tokens a second: a notes question spent its whole cap of 2,048 tokens thinking,
163 s, and no answer came. A fast machine finishes well inside the limit; Detailed asks for thinking and keeps all of it."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator

from tessellate.ai import presets

THINK_SECONDS = 20.0
#: A list so a test can set the clock.
clock = [time.monotonic]


def enough(ask: Callable[[str | None], Iterator[dict]], mode: str | None) -> Iterator[dict]:
    """The pieces of `ask(mode)`, asked again without thinking when Normal's thinking passes the limit with nothing
    else begun. Only once: a model that thinks whatever it is told is let run."""
    stream = ask(mode)
    if presets.resolve(mode).id != presets.DEFAULT_MODE:
        yield from stream
        return
    started, thinking = clock[0](), True
    try:
        for piece in stream:
            thinking = thinking and "thinking_delta" in piece
            if thinking and clock[0]() - started > THINK_SECONDS:
                break
            yield piece
        else:
            return
    finally:
        if hasattr(stream, "close"):
            stream.close()
    yield from ask(presets.BACKGROUND_MODE)
