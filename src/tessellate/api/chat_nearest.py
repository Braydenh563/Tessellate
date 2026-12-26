"""The closest note as a turn's events, where the app was about to say the notes do not hold it (`ai/ask_nearest.py`)."""

from __future__ import annotations

import re

from collections.abc import Callable

from tessellate.ai import ask_nearest, grounding, personal, tag_stem
from tessellate.api.chat_request import _StreamRequest
from tessellate.core import deps
from tessellate.repo import chat_pool as chat_pool_repo, tags as tags_repo
from tessellate.core.config import user_now

#: `composer._words`, handed in (`tests/test_composer_boundary.py`).
Words = Callable[[str], list[str]]


def _events(found: tuple[str, list[dict], str], asks: list[str] | tuple = ()) -> list[dict]:
    text, rows, subject = found
    frame = {"note_ids": [rows[0]["note_id"]], "subject": subject, "refs": []}
    return [{"type": "answer", "delta": text},
            {"type": "grounding", "sentences": rows, "next": list(asks)[:4], "support": grounding.composed_support(None, rows), "exact": True},
            {"type": "frame", "frame": frame}]


def _asks_the_notebook(req: _StreamRequest) -> bool:
    return not (req.images_raw or req.skill or req.body.note_ids)


def instead_of_a_miss(req: _StreamRequest, result: dict, follow, missed: bool, words: Words) -> list[dict] | None:  # noqa: ANN001
    """The composer found no line to say, or refused a how-to the notes only touch on. A question that could be
    about the world needs a note with every one of its words; the person's own needs most of them."""
    if follow or result.get("shape") == "help" or result.get("held") or not _asks_the_notebook(req):
        return None
    question = req.question or ""
    if missed or result.get("steps_unsaid"):
        found = ask_nearest.said(req.session, question, words, everything=personal.general(question)) or ask_nearest.priced(req.session, question, words) or _another(req, question, words)
    else:
        #: A comparison is built from each side's notes: one note naming both sides does not answer it better.
        found = None if "compare" in str(result.get("shape")) else _better(req, question, result, words)
    return _events(found, result.get("next") or ()) if found else None


def _another(req: _StreamRequest, question: str, words: Words) -> tuple | None:
    """"What colour is the bathroom paint" over the hall's: what is not said, then the line on another of the same."""
    thing = personal.the_thing(question)
    found = ask_nearest.sibling(req.session, thing[1], words) if thing else None
    return (f"Your notes do not say {thing[0]}. {found[0]}", *found[1:]) if thing and found else None


def _better(req: _StreamRequest, question: str, result: dict, words: Words) -> tuple | None:
    """Another note, when the ones the answer cites are not on what was asked."""
    cited = [row["note_id"] for row in result.get("grounding") or [] if row.get("note_id") and row.get("kind") in (None, "note")]
    again = ask_nearest.elsewhere(req.session, question, cited, words)
    return ask_nearest.said(req.session, question, words, **again) if again else None


def off_subject(req: _StreamRequest, result: dict, follow, words: Words) -> dict:  # noqa: ANN001
    """The result as a miss, when the notes it quotes say none of what was asked: "what is my dentist called" quoted
    a meeting and then said nothing mentions a dentist."""
    if follow or not _asks_the_notebook(req):
        return result
    cited = [row["note_id"] for row in result.get("grounding") or () if row.get("note_id")]
    missing = ask_nearest.unsaid(req.session, req.question or "", str(result.get("text") or ""), cited, words, user_now(deps.get_config())) if result.get("grounding") else ask_nearest.never_said(req.session, req.question or "")
    if not missing:
        return result
    named = " or ".join(f"“{w}”" for w in missing[:3])
    return {**result, "grounding": [], "text": f"There's nothing in your notes about {named}. Want to try a different word?"}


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


_NOTES_ABOUT = re.compile(r"^(?:You have|I found|There are) (?P<n>\w+) notes (?:about|on) (?P<on>[\w' -]{4,60}?)(?:; \w+ (?:is|are) filed under it)?\.")


def names_what_is_missing(session, text: str, words_of: Words) -> str:  # noqa: ANN001
    """"You have six notes about kitchen renovation", when no note at all says "renovation", names the word nobody wrote and
    what the notes do hold: a note on one word of a subject is not a note on the subject."""
    found = _NOTES_ABOUT.match(text)
    words = words_of(re.sub(r"\bin (?:detail|full|short|brief)\W*$", "", found["on"])) if found else []
    missing = [w for w in words if not _kept_somewhere(session, w)]
    held = [w for w in words if w not in missing]
    if not missing or len(words) > 4:
        return text
    rest = f"{found['n'].capitalize()} mention {_quoted(held)}." if held else f"These {found['n']} come closest."
    return f"None of your notes mention {_quoted(missing)}. {rest}{text[found.end():]}"


def _kept_somewhere(session, word: str) -> bool:  # noqa: ANN001
    """A note says the word or its short form ("uni"), or is filed under it as a tag or a category."""
    short = [s for s, whole in tag_stem.ABBREVIATIONS.items() if tag_stem.stem(whole) == tag_stem.stem(word)]
    if any(_said_somewhere(session, w) for w in (word[: max(4, len(word) - 2)], *short)) or chat_pool_repo.category_note_ids(session, word, 1):
        return True
    return any(tag_stem.stem(word) == tag_stem.stem(tag.lower()) for tag in tags_repo.counts(session))


def _said_somewhere(session, stem: str) -> bool:  # noqa: ANN001
    """A note says a word that starts so: "expensive" does not say "pension"."""
    starts = re.compile(rf"\b{re.escape(stem)}", re.I)
    return any(starts.search(note.content or "") for note in chat_pool_repo.containing_text(session, stem, 50))


def _quoted(words: list[str]) -> str:
    """The words in quotation marks, "or" between them."""
    return " or ".join(f"“{w}”" for w in words)
