"""The general answerer's turn: a request about anything, answered by the app itself with no model (L-chat-3671).

`ai/composer_general.py` writes the answer. Here the notes come first: a note on the very subject asked is the better
answer, so the turn is left to the notebook's own readers; one that only mentions it is offered after the answer.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_general, composer_known, composer_request
from tessellate.api.chat_cited import _closing_name
from tessellate.repo import chat_pool as chat_pool_repo

#: Kinds a note could answer better; a sum, a rewrite or a letter is the same whatever the notes hold.
_NOTES_COULD = frozenset({"teach", "advice", "article"})
#: Kinds that hold whatever is attached or open: help in an emergency, a feeling, work on text that came with the ask.
_WHATEVER = frozenset({"urgent", "reword", "feeling"})
#: Kinds that wait for the app's other readers: only an opening of the encyclopedia, or a reply to very little.
_LATER = frozenset({"article", "vague", "cannot"})


def _subject(general: composer_general.General) -> str:
    said = re.sub(r"\b(?:work|works|form|happen|mean|made of|made)$", "", general.subject.lower()).strip(" ?.!")
    return composer_known.plain(said)


def _own_notes(session, general: composer_general.General) -> tuple[bool, list]:  # noqa: ANN001
    """(whether a note is about the subject, the notes that only mention it)."""
    subject = _subject(general)
    words = subject.split()
    if not words or len(words) > 5:
        return False, []
    rows = chat_pool_repo.containing_text(session, max(words, key=len), 30)
    held = [row for row in rows if all(w in composer_known.plain(row.content or "") for w in words)]
    about = any(set(words) <= set(composer_known.plain(_closing_name(row.content or "")).split()) for row in held)
    return about, held[:2]


def _mentions(rows: list) -> str:
    names = [f"[{name}](#/notes/{row.id})" for row in rows if (name := _closing_name(row.content or ""))]
    return f"\n\nYour notes mention it too: {' and '.join(names)}." if names else ""


#: The Why trail's step, in place of "searched your notes".
STEP = "Answered from what is built into the app, not from your notes."


def _attached(body) -> bool:  # noqa: ANN001
    return bool(body.note_ids or body.document_ids or body.file_ids or body.media_file_ids or body.board_ids or body.thing_refs)


def _elsewhere(req, general: composer_general.General, follow, web: bool) -> bool:  # noqa: ANN001
    """Whether another reader has the better claim: the web when it is on, what is attached or open, the talk so far."""
    body = req.body
    if general.kind in _WHATEVER:
        return False
    if web and composer_general.WEB in general.text:
        return True
    if general.kind in ("maths", "draft"):
        return False
    return bool(_attached(body) or follow or general.kind == "vague" and (body.open_note_id or body.open_document_id or req.history))


def events(req, now, seed: str = "", *, follow=None, web: bool = False, at_once: bool = False) -> list[dict] | None:  # noqa: ANN001
    """The turn's events, or None when it is the notebook's. `at_once`: only what comes before the app's other readers."""
    general = composer_general.answer(req.body.question or req.question or "", now.date(), seed)
    if general is None or at_once and general.kind in _LATER or _elsewhere(req, general, follow, web):
        return None
    text = general.text
    if general.kind in _NOTES_COULD:
        about, held = _own_notes(req.session, general)
        if about:
            return None
        text += _mentions(held)
    said: list[dict] = [{"type": "answer", "delta": text, "read_by": STEP}]
    if general.asks:
        said.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": general.asks}})
    return said


def with_act(question: str, now) -> tuple[str, str]:  # noqa: ANN001
    return composer_general.with_general(question, now.date())


def unknown(question: str, seed: str = "") -> str:
    return composer_general.unknown(composer_request.read(question, seed))
