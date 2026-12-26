"""The model path degrades to the composed one (CHAT_PLAN "The degrade tests", protocol step 7; L-chat-21).

"Nothing the model does can leave the bubble with less than the composer would
have shown." A model that fails (refused, timed out, died after its first or
last word) already left the composed draft under MODEL_STOPPED_NOTE
(`chat_turn._model_stream_events`); one that finished with no words, or with
words of which no sentence the notes back (each has a figure or a name in none
of the notes nor the question, `validate.source_check`), did not: the bubble
was blank, or held only what the notes never said. Each now leaves the composed
answer, and its stats say `composition.fallback` so the turn's record shows it.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from tessellate.ai import librarian, own_facts, relevance, source_check, validate
from tessellate.api import chat_general
from tessellate.api.chat_said import MODEL_STOPPED_NOTE, MODEL_UNBACKED_NOTE

_SENTENCE = re.compile(r"(?<=[.?!])\s+")


def _unbacked_throughout(text: str, prepared: dict, question: str, clock: list[str]) -> bool:
    sentences = [s for s in _SENTENCE.split(text.strip()) if len(s.split()) >= 3]
    if not sentences:
        return False
    #: The time words the prompt worked out for each note ("in 5 days") back the model as they do in the
    #: final check (`chat_turn._note_with_hint`, Z69): without them a right answer was thrown away.
    #: Today's date from the prompt's clock backs "Saturday, 12 December" as it does in the final check (L-chat-409).
    sources = [question, *clock, *(f"{note.get('content') or ''}{librarian._dates_hint(note)}" for note in prepared.get("notes") or [])]
    return all(validate.source_check(sentence, sources, question) for sentence in sentences)


def falls_back(text: str, prepared: dict, req, messages: list[dict]) -> bool:  # noqa: ANN001
    """Whether a finished model answer is replaced by the composed draft: there is one, and the answer says nothing
    the notes back. One that is partly true is kept, and the check under it names the rest: cutting a true answer is worse
    than leaving a doubtful one. `messages` is the prompt the model read, for its clock."""
    question = req.question or ""
    if not prepared.get("fallback_text"):
        return False
    #: A question anyone could answer is not answered worse for going past the notes; `chat_general.own_mark` says it did.
    if text.strip() and relevance.goes_past(question, prepared.get("notes") or []):
        return False
    if not text.strip() or chat_general.own_verdict(req, prepared, text).word == own_facts.MADE_UP:
        return True
    return _unbacked_throughout(text, prepared, question, source_check.prompt_clock(messages)) and not chat_general.says_something_read(req, prepared, text)


def _stopped_note(why: str) -> str:
    """The line under a composed answer; `why` is the model's own reason when it has one (low memory, a crash)."""
    return f"{why} This is Atlas's answer from your notes." if why else MODEL_STOPPED_NOTE


def fallback_events(prepared: dict, stats: dict | None, composition: dict, streamed_any: bool, rejected: str = "", why: str = "") -> Iterator[dict]:
    """The composed draft as the answer (replacing any words already sent), then the stats marked as a fallback.

    `rejected` is the model's finished answer when the notes backed none of it: the note then says so,
    since the model did not stop."""
    note = MODEL_UNBACKED_NOTE if rejected.strip() else _stopped_note(why)
    said = f"{prepared['fallback_text']}\n\n{note}"
    yield {"type": "answer_final", "text": said} if streamed_any else {"type": "answer", "delta": said}
    yield {"type": "stats", **(stats or {}), "composition": {**composition, "fallback": True}}


#: Agent events that are not a hand-over: anything else (a card that waits, a question, a run) is the turn's answer.
_NOT_A_HANDOVER = frozenset({"answer", "answer_final", "thinking", "tool", "plan", "step", "stats", "status"})


def _says_words(event: dict) -> bool:
    return event.get("type") in ("answer", "answer_final") and bool(str(event.get("delta") or event.get("text") or "").strip())


def _composed_instead(event: dict, composed: str | None) -> dict:
    """The composed answer in place of a made-up one, or the event's own line when nothing was composed."""
    return {"type": event["type"], "text": f"{composed}\n\n{MODEL_UNBACKED_NOTE}" if composed else event["text"]}


def agent_or_notes(agent_events: Iterator[dict], notes_events, composed: str | None = None) -> Iterator[dict]:  # noqa: ANN001
    """The agent's events, with the notes answer in place of a turn that gave the person nothing (L-chat-354).

    A model that died before it wrote a word (its one plain line is held back) or finished with no words
    and no card leaves the answer the engine composes from the notes, under MODEL_STOPPED_NOTE: the same
    exit the plain path takes. Words that already reached the person, a card or a question stay as they are.
    `notes_events` is called only then. An answer the agent's own check found made up gives way to the
    `composed` one, as the plain path's does."""
    spoke = handed = died = False
    why = ""
    for event in agent_events:
        if event.get("type") == "answer" and event.get("offline") and not spoke:
            died = True  # the failure line; the notes answer follows the rest of the turn's own events
            why = event.get("why", "")
            continue
        if event.get("made_up"):
            event = _composed_instead(event, composed)
        spoke = spoke or _says_words(event)
        handed = handed or event.get("type") not in _NOT_A_HANDOVER
        yield event
    if spoke or handed:
        return
    for event in notes_events():
        yield event
    if died:
        yield {"type": "answer", "delta": f"\n\n{_stopped_note(why)}"}
