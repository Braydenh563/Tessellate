"""Continue on a stopped answer: the question that was asked, with the words so far, and one answer that grows.

"Continue from where you stopped" went out as a question of its own, so the notes were searched for "stopped" and
"finished" and a second answer began (audit 2026-12-22 a1 harness). The page now sends the question again with
`continue_from`, the words on screen."""

from __future__ import annotations

import re
from collections.abc import Iterator

from tessellate.ai import think_limit

CARRY_ON = (
    "Your last answer was cut off. Write only what comes after its last word, starting with the next word. "
    "Repeat none of it, and do not say that you are continuing."
)
#: How much of a stopped answer the model is shown again: its end is what it carries on from.
_CARRY_CHARS = 6000


def words_so_far(cut: str | None) -> str:
    """The stopped words an answer starts with. A last word with no stop after it may be half a word, so it is left
    for the model to write again."""
    cut = cut or ""
    if not cut.strip():
        return ""
    if cut.rstrip()[-1] in ".!?:":
        return cut if cut[-1].isspace() else f"{cut} "
    return re.sub(r"\S+$", "", cut) or f"{cut} "


def pieces(req, messages: list) -> Iterator[dict]:  # noqa: ANN001
    """The model's stream for this turn; on Continue the words so far come first, and it is asked for the rest."""
    before = words_so_far(req.body.continue_from)
    if before:
        yield {"content_delta": before}
        messages = [*messages, {"role": "assistant", "content": before.strip()[-_CARRY_CHARS:]}, {"role": "user", "content": CARRY_ON}]
    model = req.model_manager.chat_model()
    yield from think_limit.enough(lambda mode: req.ollama.chat_stream(model, messages, mode), req.mode, model)


def heard_once(cut: str | None, said: list[str]) -> str:
    """The answer's text: `said` joined, or without the words so far when the model began the answer over again."""
    before = words_so_far(cut).strip()
    again = "".join(said[1:]).lstrip()
    return again if before and again.startswith(before[:40]) else "".join(said)
