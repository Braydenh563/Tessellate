"""The general answerer's turn: a request about anything, answered by the app itself with no model (L-chat-3671).

`ai/composer_general.py` writes the answer. Here the notes come first: a note on the very subject asked is the better
answer, so the turn is left to the notebook's own readers; one that only mentions it is offered after the answer.
"""

from __future__ import annotations

import re

from tessellate.ai import app_howto, composer_general, parity_reads, personal, task_acts
from tessellate.api import typed_line
from tessellate.api.chat_cited import _closing_name
from tessellate.repo import chat_pool as chat_pool_repo

typed_line.AS_TYPED[0] = composer_general.complete_as_typed
#: Kinds a note could answer better; a sum, a rewrite or a letter is the same whatever the notes hold.
_NOTES_COULD = frozenset({"teach", "advice", "article", "sides"})
#: Kinds that hold whatever is attached or open: help in an emergency, a feeling, work on text that came with the ask.
_WHATEVER = frozenset({"urgent", "reword", "feeling"})
#: Kinds that wait for the app's other readers: only an opening of the encyclopedia, or a reply to very little.
_LATER = frozenset({"article", "sides", "vague", "cannot"})


def _own_notes(session, general: composer_general.General) -> tuple[bool, list]:  # noqa: ANN001
    """(whether the notes answer this better, the notes that only mention it)."""
    held: list = []
    named: list[bool] = []
    sides = composer_general.subject_words(general)
    for words in sides:
        if len(words) > 5:
            continue
        rows = chat_pool_repo.containing_text(session, max(words, key=len), 30)
        rows = [row for row in rows if set(words) <= set(composer_general.note_words(row.content or ""))]  # whole words: "tie" is not in "tiers"
        named.append(bool(rows))
        held += rows
        #: A pair is theirs when one note weighs both: a note called "Coffee" does not settle tea or coffee.
        both = {w for side in sides for w in side} if general.kind == "sides" else set(words)
        if any(_settles(row.content or "", words, both, general) for row in rows):
            return True, held[:2]
    return general.loose and any(named), held[:2]


def _settles(text: str, words: list[str], both: set[str], general: composer_general.General) -> bool:
    if not both <= set(composer_general.note_words(text)):
        return False
    return set(words) <= set(composer_general.note_words(_closing_name(text))) or _tells(text, words, general)


def _tells(text: str, words: list[str], general: composer_general.General) -> bool:
    """A line of the note that is on the subject: "Espresso is a strong coffee", or the whole of what a "how to" asks."""
    if general.kind == "advice":
        return len(words) > 1 and any(set(words) <= set(composer_general.note_words(line)) for line in text.splitlines())
    text = re.sub(r"[*_`]{1,3}", "", text)  # "A **process** is a program in execution"
    said = r"\W+(?:\w+\W+)?".join(re.escape(w) for w in words)
    return bool(re.search(rf"(?:^|[.!?]\s|[-*]\s)(?:the |an? )?{said}s?(?: (?:is|are|means|was|were)\b|: | - )", text, re.I | re.M))


def _mentions(rows: list) -> str:
    names = [f"[{name}](#/notes/{row.id})" for row in rows if (name := _closing_name(row.content or ""))]
    return f"\n\nYour notes mention it too: {' and '.join(names)}." if names else ""


#: The Why trail's step, in place of "searched your notes".
STEP = "Answered from what is built into the app, not from your notes."


APP_STEP = "Answered from the app's own Guide."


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


def _about_the_app(req, at_once: bool) -> list[dict] | None:  # noqa: ANN001
    """The Guide's answer to a question about the app, with the button that opens the place, unless a note is about it."""
    question = req.body.question or req.question or ""
    if not at_once or _attached(req.body) or (held := composer_general.about_the_app(question)) is None:
        return None
    found, subject = held
    if _own_notes(req.session, composer_general.General("", "app", subject))[0] or parity_reads.answer(req.session, question) is not None:
        return None
    reply = app_howto.shown([found["content"]], found["badges"])
    return [{"type": "answer", "delta": reply["text"], "read_by": APP_STEP}, *([{"type": "offer", "offer": reply["offer"]}] if reply["offer"] else [])]


def _with_its_day(session, question: str, today) -> tuple[str, str]:  # noqa: ANN001
    """A study plan for an exam the notes give a day to is laid out up to that day, and says which note it came from."""
    subject = composer_general.study_subject(question)
    words = composer_general.note_words(subject)
    if not words:
        return question, ""
    for row in chat_pool_repo.containing_text(session, max(words, key=len), 30):
        text = row.content or ""
        if set(words) <= set(composer_general.note_words(text)) and (day := composer_general.study_day(text, today)):
            return f"{question.rstrip(' ?.!')} on {day}", f"\n\nThe day, {day}, is from [{_closing_name(text)}](#/notes/{row.id})."
    return question, ""


def _own_choice(session, question: str) -> bool:  # noqa: ANN001
    """"what should i eat": a favourite their notes name comes before a card of ideas."""
    return bool(personal.asked(question) and personal.answer(question, lambda: personal.notes_of(session)))


def _to_make(general: composer_general.General, question: str) -> bool:
    """"create a checklist for the kitchen: a, b" is a note to make, not a list to write out."""
    return general.kind == "reword" and task_acts.read_checklist_note(question) is not None


def events(req, now, seed: str = "", *, follow=None, web: bool = False, at_once: bool = False) -> list[dict] | None:  # noqa: ANN001
    """The turn's events, or None when it is the notebook's. `at_once`: only what comes before the app's other readers."""
    if (app := _about_the_app(req, at_once)) is not None:
        return app
    question, held = _with_its_day(req.session, req.body.question or req.question or "", now.date())
    general = composer_general.answer(question, now.date(), seed)
    if general is None or at_once and general.kind in _LATER or _elsewhere(req, general, follow, web) or _to_make(general, question):
        return None
    text = general.text + held
    if general.kind in _NOTES_COULD:
        about, mentioned = _own_notes(req.session, general)
        if about or general.kind == "advice" and _own_choice(req.session, question):
            return None
        text += _mentions(mentioned)
    said: list[dict] = [{"type": "answer", "delta": text, "read_by": STEP}]
    if general.asks:
        said.append({"type": "offer", "offer": {"kind": "ask", "label": "", "asks": general.asks}})
    return said


def with_act(question: str, now) -> tuple[str, str]:  # noqa: ANN001
    return composer_general.with_general(question, now.date())
