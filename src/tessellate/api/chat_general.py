"""What a model's turn is about, once the search has answered (INBOX 1997, L-chat-3653 to L-chat-3656).

A chat layer beside `chat_turn`: which found notes a model is sent (`floored`), whether the turn is general
knowledge, the app's own help or the notes' (`settle`), the preset small talk runs in (`mode_for`), and the last
question a turn like "show me an example" leans on (`stands_for`). The composer's turns do not come here."""

from __future__ import annotations

import re
from collections.abc import Iterator

from sqlalchemy.orm import Session

from tessellate.ai import agent, capability, cite_marks, drafting, fact_check, general_ask, held_words, intent, librarian, meaning
from tessellate.ai import memory, own_facts, presets, relevance
from tessellate.api import chat_recent
from tessellate.core import deps
from tessellate.core.config import user_now
from tessellate.core.sentence_end import SENTENCE_GAP, sentences
from tessellate.entry import manager_text

#: A general question whose model said nothing.
NOTHING_SAID = "The model gave no answer to that. Ask again, or pick another model."


#: Read by the chat route through this module, the one door to the writing readers.
is_only_written = drafting.is_only_written


def _searched(found, question: str, held: bool, as_of, widen: int) -> bool:  # noqa: ANN001
    """Whether the notes came from a search of this question's words, and not from the person, a day or Ask again."""
    return (
        found.for_model and not found.unsearched and found.detected == intent.NOTES and found.stats is None and as_of is None
        and not (held or widen or found.window)
    )


def _for_draft(question: str, entries: list) -> list:
    """The notes a draft to somebody reads (L-chat-953)."""
    kept = {n["id"] for n in drafting.draft_notes(question, [{"id": e.id, "content": manager_text.readable_content(e)} for e in entries])}
    return [e for e in entries if e.id in kept]


def floored(session: Session, question: str, found, held: bool, as_of, widen: int, more: bool = False) -> None:  # noqa: ANN001
    """Leaves on `found` only the notes that bear on the question."""
    if _searched(found, question, held, as_of, widen):
        if drafting.names_whom(question):
            found.entries = _for_draft(question, found.entries)
        else:
            found.entries = relevance.keep(session, question, found, deps.get_embeddings(), more, found.theirs)
        found.connected_ids = found.connected_ids & {e.id for e in found.entries}


def _taught(question: str, topics: bool) -> bool:
    """Whether a question no note bears on goes to the model as general. `topics`: a bare topic does too (Chat with no
    tools: in the Ask box it is a search, and an agent may have a tool for it). One on a place in the app ("what can I use
    the graph for") is the app's own."""
    from tessellate.ai import help_chat

    places = {meaning.stem(tab) for tab in help_chat.TAB_TOPICS}
    if (about := general_ask.the_subject(question)) and about <= places and not general_ask.is_topic(question):
        return False
    return general_ask.is_general(question) or (topics and general_ask.is_topic(question))


def _without_rows(found) -> list[dict]:  # noqa: ANN001
    """The turn set to read nothing: no notes, no records, no reason for a match."""
    found.entries, found.connected_ids = [], set()
    found.mode, found.match_info, found.items = "none", {}, []
    return []


def _on_it(question: str, found, notes: list[dict]) -> list[dict]:  # noqa: ANN001
    """`notes` less the records an open question does not name."""
    if drafting.names_whom(question):
        return drafting.draft_notes(question, notes)
    if not relevance.is_open(question):
        return notes
    mine = {e.id for e in found.entries}
    return [n for n in notes if (n.get("kind") in (None, "note") and n.get("id") in mine) or relevance.names_it(question, n)]


def _own_kind(question: str, teaches: str) -> str:
    """What a question no note bears on is: about the app, anyone's to answer, or still the notes'."""
    if librarian.app_help_fits(question):
        return intent.ABOUT_APP
    return intent.GENERAL if _taught(question, teaches == TOPICS) else intent.NOTES


def settle(question: str, found, notes: list[dict], held: bool, as_of, teaches: str) -> list[dict]:  # noqa: ANN001
    """The notes and records the model reads (none for a question sent on to its own knowledge); sets `found.detected` when
    none of them answers the question and it is about the app or something anyone could teach. `teaches` is `may_teach`'s:
    "" where the answer is the notes' alone."""
    if teaches and found.detected == intent.SMALLTALK and general_ask.asks_more_than_chat(question):
        found.detected = intent.GENERAL
    if teaches == ASKED and not held and found.stats is None and found.detected == intent.NOTES:
        found.detected = intent.GENERAL
        return _without_rows(found)
    if not _searched(found, question, held, as_of, 0):
        return notes
    notes = notes if found.theirs else _on_it(question, found, notes)
    if notes or not teaches:
        return notes
    kind = intent.NOTES if found.theirs else _own_kind(question, teaches)
    if kind != intent.NOTES:
        found.detected = kind
        return _without_rows(found)
    return notes


def mode_for(kind: str, mode: str | None, images) -> str | None:  # noqa: ANN001
    """Small talk and the app's own questions run without thinking, whatever the person's preset, and general knowledge
    does under Normal; a picture does not."""
    if images:
        return mode
    if kind == intent.GENERAL and presets.resolve(mode).id == presets.DEFAULT_MODE:
        return presets.TEACH_MODE
    return presets.CHAT_MODE if kind in (intent.SMALLTALK, intent.ABOUT_APP) else mode


#: What `may_teach` says: general questions, bare topics as well, or this very turn (`sent_on`).
QUESTIONS, TOPICS, ASKED = "questions", "topics", "asked"


def may_teach(body, skill=None, use_tools: bool = False) -> str:  # noqa: ANN001
    """What a model may answer from what it knows, "" for nothing: From your notes was chosen, a picture is what its own
    question is about, or Agent mode has the web for a question that turns on today."""
    from tessellate.ai import utilities

    if body.answer_from == SENT_ON:
        return ASKED
    if body.answer_from == "notes" or body.image_media_ids or skill:
        return ""
    if use_tools and utilities.web_on() and general_ask.needs_today(body.question):
        return ""
    return QUESTIONS if use_tools or body.notes_only else TOPICS


def is_taught(req, by_model: bool) -> bool:  # noqa: ANN001
    """Whether a model answers this turn as a lesson, so no reader over the person's own rows takes it first."""
    return by_model and bool(may_teach(req.body, req.skill, getattr(req, "use_tools", False))) and general_ask.is_lesson(req.question or "")


def is_one_lesson(req, parts: list[str], by_model: bool) -> bool:  # noqa: ANN001
    """Whether asks joined by "and" are one thing to teach. A part the app works out itself (a sum) stays its own."""
    from tessellate.ai import utilities

    return (
        by_model and bool(may_teach(req.body, req.skill, getattr(req, "use_tools", False)))
        and general_ask.is_general(req.question or "") and not any(utilities.kind_of(part) for part in parts)
    )


def no_count(question: str, teaches: str, detected: str, stats) -> tuple:  # noqa: ANN001
    """What the app worked out for the turn, without a reading of the person's own rows where a lesson was asked ("plan a
    three day trip to Rome" was answered with today's reminders). Something to write looks in the notes first ("an email to Mr
    Osei about the boiler" spoke of "our office" with his note unread) and is the model's own when none bears on it (`settle`)."""
    from tessellate.ai import utilities

    if teaches and stats is not None and detected != intent.UTILITY and general_ask.is_lesson(question):
        return detected, None
    if teaches and detected == intent.GENERAL and utilities.kind_of(question) == "generate":
        return intent.NOTES, stats
    return detected, stats


def made_by_model(question: str, by_model: bool, detected: str, stats) -> tuple:  # noqa: ANN001
    """The kind of turn "write me a poem" or "translate this" is with a model to make it: the model's own, unless it is
    about the person."""
    from tessellate.ai import utilities

    if not by_model or detected != intent.SMALLTALK or utilities.kind_of(question) not in ("translate", "generate"):
        return detected, stats
    return (intent.NOTES if general_ask.is_personal(question) else intent.GENERAL), stats


def sent_on(body):  # noqa: ANN001, ANN201
    """The turn with "..., from general knowledge" read as the choice it is: asked of the model, whatever answers by default."""
    asked = general_ask.sent_on(body.question)
    return body.model_copy(update={"question": asked, "answer_from": SENT_ON}) if asked else body


#: `answer_from` of such a turn. Not "notes", so a model answers it.
SENT_ON = "knowledge"


def offer(req) -> list[dict]:  # noqa: ANN001
    """The one press under a miss in From your notes: the same question, asked of the model."""
    if req.body.answer_from != "notes" or req.body.peek or not req.ollama.is_running() or not relevance.is_open(req.question or ""):
        return []
    return [{"type": "offer", "offer": {"kind": "ask", "label": "", "asks": [general_ask.offered(req.question)]}}]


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


def example_ask(session: Session, question: str, history: list[dict] | None) -> str:
    """For a turn the app answers: "show me an example" is one of the asks about the person's own notes after "what can you do?",
    and the last question again after one about the notes; "" for any other turn."""
    if not (general_ask.asks_example(question) and (last := general_ask.leans_on(question, history))):
        return ""
    if intent.needs_retrieval(intent.classify(last)):
        return last
    return next(iter(chat_recent.own_asks(session)), "What are my latest notes?")


def is_own_example(body) -> bool:  # noqa: ANN001
    """Whether the turn asks for an example of what the app itself does, right after asking that. The app answers it, with
    a model up too (`example_ask`): a small one described notes that are not there ("Tuesday Brain Dump")."""
    return general_ask.asks_example(body.question) and capability.asks_overview(general_ask.leans_on(body.question, asked_before(body)))


def noted(prepared: dict, t) -> frozenset[int]:  # noqa: ANN001
    """The note numbers the model has been shown so far this turn: the prompt's own, and each note a tool gave it."""
    return cite_marks.noted_in(prepared.get("notes") or []) | frozenset(t.touched_note_ids)


#: What the notebook holds. "I've added two worked examples" and "I saved the day" change nothing in it.
_HELD = re.compile(r"\b(?:notes?|notebook|reminders?|to-?dos?|tasks?|tags?|categor(?:y|ies)|boards?|mind ?maps?|documents?)\b", re.IGNORECASE)


def _claims(said: str) -> list[dict]:
    """The heads-up when a sentence of a taught answer says something of the notebook's was made or changed."""
    text = " ".join(s for s in sentences(said) if _HELD.search(s))
    return agent.claim_notice(text, agent.unsupported_claims(text, set()), False)



def taught(kind: str, events, question: str = "") -> Iterator[dict]:  # noqa: ANN001
    """The model's events, then the app's one line saying a general answer is not from the notes. None under an answer
    that only says nothing was found, which claims no knowledge, nor under the app's own line for a model that failed. A
    claim to have saved something gets the agent's heads-up in its place."""
    said: list[str] = []
    failed = False
    for event in events:
        failed = failed or bool(event.get("offline"))
        if event.get("type") == "answer":
            said.append(str(event.get("delta") or ""))
        yield event
    text = "".join(said).strip()
    if kind != intent.GENERAL or not text or failed:
        return
    if notice := _claims(text):
        yield from notice  # "I created a note titled Jokes", from a turn that has no tools
    elif not fact_check.says_nothing_found(text, question):
        yield {"type": "answer", "delta": f"\n\n{general_ask.mark_for(question)}"}


_OF_A_NOTE = re.compile(r"\b(?:your|the) (?:\w+ )?notes?\b|\byou (?:wrote|noted|said|saved)\b", re.IGNORECASE)


def claims_a_note(text: str, unbacked: list[str]) -> bool:
    """Whether a sentence that speaks for the notes holds something none of them does."""
    return any(_OF_A_NOTE.search(s) and any(claim in s for claim in unbacked) for s in SENTENCE_GAP.split(text))


def _notes_read(prepared: dict) -> list[str]:
    return [str(n.get("content") or "") for n in [*prepared["notes"], *(prepared.get("model_notes") or [])]]


def _read_for(req, prepared: dict) -> list:  # noqa: ANN001
    """What the turn's model was given to answer from: the notes sent, and what the person has said of themselves."""
    told = memory.told(req.session, req.question or "", librarian.profile_from_config(deps.get_config()))
    return own_facts.at_hand([*prepared["notes"], *(prepared.get("model_notes") or [])], req.history, told)


def own_verdict(req, prepared: dict, answer: str) -> own_facts.Verdict:  # noqa: ANN001
    """What an answer about the person is worth against what was read."""
    if req.images_raw or req.image_context:
        return own_facts.Verdict(own_facts.STANDS)
    return own_facts.judge(req.question or "", answer, _read_for(req, prepared), user_now(deps.get_config()))


def held(req, prepared: dict, events: Iterator[dict]) -> Iterator[dict]:  # noqa: ANN001
    """The model's words as they come, held at a fact about the person that nothing read holds until it is checked."""
    read = None if req.images_raw or req.image_context else _read_for(req, prepared)
    return held_words.held_until_checked(events, req.question or "", lambda: read, user_now(deps.get_config()))


def says_something_read(req, prepared: dict, answer: str) -> bool:  # noqa: ANN001
    return own_facts.says_something_read(req.question or "", answer, _read_for(req, prepared), user_now(deps.get_config()))


_ASKS_A_PAGE = re.compile(r"\b(?:links?|urls?|web ?(?:site|page)s?|sites?|pages?|online|address(?:es)?|download|internet|docs|documentation)\b", re.IGNORECASE)


def without_made_up_links(req, prepared: dict, t) -> str:  # noqa: ANN001
    """The answer to a question about the person without a web address of the model's own. A turn that ran a tool, or
    read a picture, may have met one that is not in the notes; one that asks for a page, or is not about them, may know one."""
    asked = req.question or ""
    if "tool" in t.sent_kinds or req.images_raw or req.image_context or not general_ask.is_personal(asked) or _ASKS_A_PAGE.search(asked):
        return t.answer_text
    earlier = [str(turn.get(side) or "") for turn in req.history or [] for side in ("question", "answer")]
    return own_facts.without_made_up_links(t.answer_text, [*_notes_read(prepared), *earlier, asked])


def _went_past(text: str, question: str, notes: list[dict]) -> str:
    """The mark for an answer said beside `notes`: "" when each of its sentences is mostly the notes' or the question's words."""
    held = general_ask.subject_stems(" ".join([question, *(str(n.get("content") or "") for n in notes)]))
    own = [stems for s in SENTENCE_GAP.split(text) if s.strip() and (stems := general_ask.subject_stems(s))]
    past = [stems for stems in own if len(stems) >= 3 and len(stems & held) * 2 < len(stems)]
    if not past:
        return ""
    if general_ask.is_made(question) and set().union(*own) & held - general_ask.subject_stems(question):
        return general_ask.WRITTEN_WITH
    return general_ask.PARTLY if notes and len(past) < len(own) else general_ask.mark_for(question)


def own_mark(req, prepared: dict, t) -> str:  # noqa: ANN001
    """The line under a model's answer to a question anyone could answer, when notes or tools were at hand and it went
    past them; "" when they hold it all, when a note is made to say what it does not (the check's own line says that),
    and for any other turn."""
    if t.conversational or not relevance.goes_past(req.question or "", prepared["notes"]) or prepared["stats"] is not None or "tool" in t.sent_kinds:
        return ""
    text = t.answer_text.strip()
    if not text or fact_check.says_nothing_found(text, req.question or ""):
        return ""
    return _went_past(text, req.question or "", prepared["notes"])
