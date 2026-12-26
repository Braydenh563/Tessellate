"""What a model's turn is about, once the search has answered (INBOX 1997, L-chat-3653 to L-chat-3656).

A chat layer beside `chat_turn`: which found notes a model is sent (`floored`), whether the turn is general
knowledge, the app's own help or the notes' (`settle`), the preset small talk runs in (`mode_for`), and the last
question a turn like "show me an example" leans on (`stands_for`). The composer's turns do not come here."""

from __future__ import annotations

import re
from collections.abc import Iterator

from sqlalchemy.orm import Session

from tessellate.ai import cite_marks, follow_general, general_ask, intent, librarian, presets, relevance
from tessellate.api import chat_recent
from tessellate.core import deps
from tessellate.core.sentence_end import sentences
from tessellate.repo import visible_notes

#: A general question whose model said nothing.
NOTHING_SAID = "The model gave no answer to that. Ask again, or pick another model."


def _asks_draft(question: str) -> bool:
    from tessellate.ai import drafting

    return drafting.asks_draft(question)


def _searched(found, question: str, held: bool, as_of, widen: int) -> bool:  # noqa: ANN001
    """Whether the notes came from a search of this question's words, and not from the person, a day or Ask again."""
    return (
        found.for_model and not found.unsearched and found.detected == intent.NOTES and found.stats is None and as_of is None
        and not (held or widen or found.window or _asks_draft(question))
    )


def floored(session: Session, question: str, found, held: bool, as_of, widen: int) -> None:  # noqa: ANN001
    """Leaves on `found` only the notes that bear on the question."""
    if _searched(found, question, held, as_of, widen):
        found.entries = relevance.keep(session, question, found, deps.get_embeddings(), found.theirs)
        found.connected_ids = found.connected_ids & {e.id for e in found.entries}


def settle(question: str, found, notes: list[dict], held: bool, as_of, teaches: bool) -> list[dict]:  # noqa: ANN001
    """The notes and records the model reads; sets `found.detected` when none of them answers the question and it is
    about the app or something anyone could teach. `teaches` is false where the answer is the notes' alone."""
    if not _searched(found, question, held, as_of, 0):
        return notes
    general = general_ask.is_general(question) and not found.theirs
    if general:
        mine = {e.id for e in found.entries}
        notes = [n for n in notes if (n.get("kind") in (None, "note") and n.get("id") in mine) or relevance.names_it(question, n)]
    if notes or not teaches:
        return notes
    if librarian.app_help_fits(question):
        found.detected = intent.ABOUT_APP
    elif general:
        found.detected = intent.GENERAL
    if found.detected != intent.NOTES:
        found.mode, found.match_info, found.items = "none", {}, []
    return notes


def mode_for(kind: str, mode: str | None, images) -> str | None:  # noqa: ANN001
    """Small talk and the app's own questions run without thinking, whatever the person's preset, and general knowledge
    does under Normal; a picture does not."""
    if images:
        return mode
    if kind == intent.GENERAL and presets.resolve(mode).id == presets.DEFAULT_MODE:
        return presets.TEACH_MODE
    return presets.CHAT_MODE if kind in (intent.SMALLTALK, intent.ABOUT_APP) else mode


def may_teach(body, skill=None, use_tools: bool = False) -> bool:  # noqa: ANN001
    """Whether a model may answer from what it knows. Not where the notes alone were asked; a picture is what its own
    question is about; and with the web on, Agent mode looks a general question up instead."""
    from tessellate.ai import utilities

    return not (body.notes_only or body.image_media_ids or skill or (use_tools and utilities.web_on()))


def asked_before(body) -> list[dict]:  # noqa: ANN001
    return [turn.model_dump() for turn in body.history]


def stands_for(question: str, searched: str, history: list[dict] | None, by_model: bool, taken: tuple = ()) -> str:
    """What the turn is routed and searched by: the question an "example" or a bare "why" leans on, else `searched`.
    `taken`: what already decided it (a window of the person's own, a scope)."""
    return (general_ask.leans_on(question, history) if by_model and searched == question and not any(taken) else "") or searched


def carried(question: str, searched: str, history: list[dict] | None) -> bool:
    """Whether a turn read against the one before it ("compare those", searched as "compare runs") carries on a question
    about the person: their notes answer it, however general its own words are."""
    asked = [str(turn.get("question") or "") for turn in history or []]
    return searched != question and bool(asked) and not general_ask.is_general(asked[-1])


def carry_on(body, today, by_model: bool) -> None:  # noqa: ANN001
    """"And Italy", "another one", "more formal" after an answer that came from no note, put as the whole question it stands
    for (`ai/follow_general.py`). After one from their notes it is the notebook's own follow-on (`composer_dialogue`)."""
    turns = asked_before(body)
    if not turns or body.skill or body.note_ids or body.document_ids or by_model and not body.composer_only:
        return
    if (turns[-1].get("frame") or {}).get("note_ids"):
        return
    whole, times = follow_general.stands_for(body.question or "", [str(t.get("question") or "") for t in turns], today)
    if whole:
        body.raw_question, body.question = body.raw_question or body.question, whole
        body.attempt += times  # the same ask once more is told another one


def example_ask(session: Session, question: str, history: list[dict] | None) -> str:
    """With no model: "show me an example" is one of the asks about the person's own notes after "what can you do?",
    and the last question again after one about the notes; "" for any other turn."""
    if not (general_ask.asks_example(question) and (last := general_ask.leans_on(question, history))):
        return ""
    if intent.needs_retrieval(intent.classify(last)):
        return last
    return next(iter(chat_recent.own_asks(session)), "What are my latest notes?")


def example_facts(session: Session, question: str, history: list[dict] | None) -> str:
    """For a model: the real asks an example of what it can do is made from. Without them a small one described a note
    that is not there ("Tuesday Brain Dump"). "" for any other turn."""
    if not general_ask.asks_example(question) or not (last := general_ask.leans_on(question, history)):
        return ""
    if general_ask.is_general(last) and intent.classify(last) == intent.NOTES:
        return ""  # an example of what was taught
    asks = "; ".join(f'"{ask}"' for ask in (chat_recent.own_asks(session) or ["What are my latest notes?"])[:3])
    return f"Give one of these as the example, word for word, and say what they would get back. Never make up a note: {asks}."


def noted(req, prepared: dict) -> frozenset[int]:  # noqa: ANN001
    """The note numbers the model has seen this turn: the prompt's own, and any note a tool may have read to it."""
    if "noted" not in prepared:
        read = visible_notes.ids_here(req.session) if req.use_tools else frozenset()
        prepared["noted"] = cite_marks.noted_in(prepared.get("notes") or []) | read
    return prepared["noted"]


#: What the notebook holds. "I've added two worked examples" and "I saved the day" change nothing in it.
_HELD = re.compile(r"\b(?:notes?|notebook|reminders?|to-?dos?|tasks?|tags?|categor(?:y|ies)|boards?|mind ?maps?|documents?)\b", re.IGNORECASE)


def _claims(said: str) -> list[dict]:
    """The heads-up when a sentence of a taught answer says something of the notebook's was made or changed."""
    from tessellate.ai import agent

    text = " ".join(s for s in sentences(said) if _HELD.search(s))
    return agent.claim_notice(text, agent.unsupported_claims(text, set()), False)


def taught(kind: str, events) -> Iterator[dict]:  # noqa: ANN001
    """The model's events, then the app's one line saying a general answer is not from the notes."""
    said = ""
    for event in events:
        said += str(event.get("delta") or "") if event.get("type") == "answer" else ""
        yield event
    if kind == intent.GENERAL and said.strip():
        #: No tool is given on this path, so a reply that says it saved something is wrong, and says so.
        yield from _claims(said)
        yield {"type": "answer", "delta": f"\n\n{general_ask.NOT_FROM_NOTES}"}
