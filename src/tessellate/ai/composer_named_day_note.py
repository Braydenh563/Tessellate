"""A day asked by its name that a note's words hold ("am I on shift on christmas day" with "I have Christmas Day off",
L-chat-746): the name is the subject to read the note by, not a window nothing was written in."""

from __future__ import annotations

from tessellate.ai.clock_words import phrase_words


def holds(p, views: list) -> bool:  # noqa: ANN001
    """True, with the plan's window dropped and the name's words added to its terms, when no note was written in the
    window and some note's text says the day's name."""
    said = phrase_words(getattr(p, "window_phrase", "") or "")
    if not (said and p.window and p.kind != "recall"):
        return False
    held = any(said in str(v.note.get("content") or "").lower() for v in views)
    if not held or any(_written_in(v, p.window) for v in views):
        return False
    p.window, p.terms = None, list(dict.fromkeys([*p.terms, *said.split()]))
    return True


def _written_in(view, window) -> bool:  # noqa: ANN001
    from tessellate.ai.composer_recall import _in_window  # noqa: PLC0415 - composer_recall imports this module

    return _in_window(view, window)
