"""The closest note as a turn's events, where the app was about to say the notes do not hold it (`ai/ask_nearest.py`)."""

from __future__ import annotations

from collections.abc import Callable

from tessellate.ai import ask_nearest, grounding, personal
from tessellate.api.chat_request import _StreamRequest

#: `composer._words`, handed in (`tests/test_composer_boundary.py`).
Words = Callable[[str], list[str]]


def _events(found: tuple[str, list[dict], str]) -> list[dict]:
    text, rows, subject = found
    frame = {"note_ids": [rows[0]["note_id"]], "subject": subject, "refs": []}
    return [{"type": "answer", "delta": text},
            {"type": "grounding", "sentences": rows, "next": [], "support": grounding.composed_support(None, rows), "exact": True},
            {"type": "frame", "frame": frame}]


def _asks_the_notebook(req: _StreamRequest) -> bool:
    return not (req.images_raw or req.skill or req.body.note_ids)


def instead_of_a_miss(req: _StreamRequest, result: dict, follow, missed: bool, words: Words) -> list[dict] | None:  # noqa: ANN001
    """The composer found no line to say, or refused a how-to the notes only touch on. A question that could be
    about the world needs a note with every one of its words; the person's own needs most of them."""
    if follow or result.get("shape") == "help" or result.get("held") or not _asks_the_notebook(req):
        return None
    question = req.question or ""
    if not (missed or result.get("steps_unsaid")):
        cited = [row["note_id"] for row in result.get("grounding") or [] if row.get("note_id") and row.get("kind") in (None, "note")]
        again = ask_nearest.elsewhere(req.session, question, cited, words)
        found = ask_nearest.said(req.session, question, words, **again) if again else None
        return _events(found) if found else None
    found = ask_nearest.said(req.session, question, words, everything=personal.general(question))
    return _events(found) if found else None


def with_verdict(req: _StreamRequest, text: str, result: dict, follow, words: Words) -> str:  # noqa: ANN001
    """A yes or no question answered with a line that says neither opens by saying so."""
    if follow or not result.get("grounding") or not ask_nearest.unsettled(req.question or "", text, words):
        return text
    return f"{ask_nearest.UNSETTLED} {text}"


def outside_the_window(req: _StreamRequest, planned, words: Words) -> list[dict] | None:  # noqa: ANN001
    """A time in the question kept only the notes written then, and there were none: a note that says the time
    itself ("feed the starter weekly in winter") is still the one asked for."""
    if not planned.window_phrase or not planned.terms or not _asks_the_notebook(req):
        return None
    found = ask_nearest.said(req.session, req.question or "", words, within=planned.window_phrase)
    return _events(found) if found else None
