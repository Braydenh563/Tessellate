"""Which notes a chat turn is bound to, and the words it is searched by.

A follow-on ("what time?", "who is it with") is read against the frame the last answer was sent with
(`ai/composer_dialogue.follow_on`); the ids are client input, so each is read again here. The same
reading scopes a model's turn (L-chat-961, CHAT_PLAN decision 75).
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import ask_focus, ask_item, composer_dialogue, composer_slots, intent, questions
from tessellate.api.chat_extra import _turn_label
from tessellate.api.chat_request import OPEN_CATEGORY_NOTES, ChatRequest, _StreamRequest
from tessellate.core import deps
from tessellate.entry import people
from tessellate.repo import visible_notes
from tessellate.search import search_manager


def apply(session: Session, body: ChatRequest) -> None:
    """Turn a scope into the closed set of notes it means.

    With no unanswered question anywhere the turn falls back to ordinary
    retrieval: an Ask over an empty set would answer from nothing, and the
    Ask box says beforehand that there are none (`askScopeQuestions`).
    A question that mentions a person is asked of that person's notes.
    """
    if body.scope != "questions":
        _ask_about_people(session, body)
        return
    ids = questions.open_note_ids(session)
    if ids:
        body.note_ids = ids
        body.attached_notes_only = True


def _ask_about_people(session: Session, body: ChatRequest) -> None:
    """"What did [[@Ada]] say about the budget": every reader sees the plain name, and a question reads the notes that
    name her, those that match best first. An ask to do something, or one with notes attached, keeps its own scope."""
    about = people.asked_about(session, body.question)
    if about is None:
        return
    body.question, body.raw_question = about[0][:20000], body.raw_question or body.question
    held = body.note_ids or body.document_ids or body.file_ids or body.media_file_ids or body.board_ids or body.thing_refs
    if held or not about[1] or intent.classify(body.question) != intent.NOTES:
        return
    hit = search_manager.retrieve_detailed(session, body.question, deps.get_embeddings(), limit=OPEN_CATEGORY_NOTES * 2, locale=body.locale)
    theirs = set(about[1])
    best = [e.id for e in hit.entries if e.id in theirs]
    body.note_ids = list(dict.fromkeys([*best, *about[1]]))[:OPEN_CATEGORY_NOTES]
    body.attached_notes_only = True


def _cited_scope(req: _StreamRequest, follow) -> list[int]:  # noqa: ANN001
    """The note the last answer led with, when this question only leans on it
    ("when is it", "how much does it cost", "what time", "what did we decide
    about it": audit 1030 Z53). It is read like an open note: the follow-on
    keeps its subject, and the slot runs on that note rather than on
    whichever note best matches the bare words."""
    if follow is not None and follow.note_ids and not req.body.note_ids:
        return _bound_scope(req, follow)
    objects = ((req.history or [{}])[-1].get("objects") or []) if req.history else []
    if not objects or req.body.note_ids or (follow is not None and follow.kind != "pronoun") or not composer_dialogue.refers_back(req.question):
        return []
    ids = _labelled(req, str(objects[0]).strip().lower())
    return [] if follow is not None and _names_another(req, follow.question, ids) else ids


def _labelled(req: _StreamRequest, label: str) -> list[int]:
    """The one visible note whose label is `label`, or none."""
    return [row.id for row in visible_notes.holding(req.session, label, limit=25) if _turn_label(row.content).lower() == label][:1]


def _names_another(req: _StreamRequest, question: str, ids: list[int]) -> bool:
    """Whether the follow-on carried in a thing that is another note's title: "when does it start" after "what should I
    pack" was answered from Packing for Tokyo still means the Tokyo trip, not the note the packing was read from."""
    typed = composer_dialogue.subject_terms(req.question)
    carried_in = [t for t in composer_dialogue.subject_terms(question) if t not in typed][:1]
    rows = visible_notes.holding(req.session, carried_in[0], limit=25, besides=ids) if carried_in else []
    return any((name := _turn_label(row.content).lower()) and re.search(rf"\b{re.escape(name)}\b", question.lower()) for row in rows)


def _bound_scope(req: _StreamRequest, follow) -> list[int]:  # noqa: ANN001
    """The framed notes: kept when `carried` found what is asked in them, else weighed by `_framed_scope`."""
    return [row.id for row in visible_notes.by_ids(req.session, follow.note_ids)] if follow.settled else _framed_scope(req, follow)


def _framed_scope(req: _StreamRequest, follow) -> list[int]:  # noqa: ANN001
    """The notes the last answer's frame binds this turn to (fable-composer-1110 F1). The ids are
    client input, so each is read again: a deleted or private note is never reached through them.
    Not bound, and searched instead, when the turn's own words are held by another note and not by
    this one ("what is the standard deviation" after the Harbor answer), or the thing it names is
    another note's title ("did I finish it" when the answer before cited the wrong note)."""
    rows = visible_notes.by_ids(req.session, follow.note_ids)
    ids = [row.id for row in rows]
    bound = " ".join(row.content or "" for row in rows).lower()
    if _said_plainly_instead(req, follow, bound):
        return []
    asked = composer_dialogue.subject_terms(req.question) if follow.kind == "bound" else []
    own = _own_words(asked, bound)
    if follow.kind == "bound" and not own and not _slot_cue(req.question):
        follow.question = req.question  # "how many sets": the note holds the words, so they are asked as typed
    if not ids or any(_visible_elsewhere(req.session, t, ids) for t in own) or any(_visible_elsewhere(req.session, t, ids, titled=True) for t in [*asked, *composer_dialogue.subject_terms(follow.question)]):
        follow.question = req.question if follow.kind == "bound" else follow.question  # let go: the turn's own words, searched
        return []
    return ids


def _framed_notes(req: _StreamRequest) -> tuple[dict, list[tuple[int, str]]]:
    """The last answer's frame, and the notes it names that can still be read, in its order."""
    frame = last_frame(req)
    held = {row.id: row.content or "" for row in visible_notes.by_ids(req.session, frame.get("note_ids") or [])} if frame else {}
    return frame, [(i, held[i]) for i in frame.get("note_ids") or [] if i in held]


def carried(req: _StreamRequest, follow):  # noqa: ANN001, ANN201
    """`follow`, or the question the framed note's own words say the turn stands for: "when do we leave?" on a
    note of dates, "who owns it?" on "Owner: Sam Lee", "the second one" on the second note used (audit 1222)."""
    if req.body.note_ids or not req.history:
        return follow
    frame, notes = _framed_notes(req)
    thing = composer_dialogue.frame_thing(frame, article=True)[0] if notes else ""
    if not thing:
        return follow
    carry, ask = composer_dialogue.composer_carry, str(frame.get("ask") or "")
    person = str(frame.get("person") or "")
    got = carry.carry(req.question, thing, notes) or (None if person and person.lower() in ask.lower() else carry.of_person(req.question, thing, notes)) or _nth_note(req, follow, frame, notes)
    return composer_dialogue.FollowOn(got[0], ask, "", "bound", note_ids=(got[1],) if got[1] else (), settled=True) if got else follow


def named_act(req: _StreamRequest) -> str:
    """The turn with "him" said as the person the last answers were about, when it is a reminder to keep."""
    frames = [t["frame"] for t in reversed((req.history or [])[-4:]) if isinstance((t or {}).get("frame"), dict)]
    carry = composer_dialogue.composer_carry
    dated = next((f for f in frames[:1] if f.get("dates")), None)
    if dated and (said := carry.offset_act(req.question, str(dated["dates"][0]), str(dated.get("ask") or ""))) != req.question:
        return said
    return carry.named_act(req.question, next((str(f["person"]) for f in frames if f.get("person")), ""))


def _nth_note(req: _StreamRequest, follow, frame: dict, notes: list) -> tuple[str, int] | None:  # noqa: ANN001
    """"tell me about the second one" when the answer listed no names: the second note it used."""
    index = composer_dialogue.composer_carry.nth_asked(req.question)
    if index is None or index >= len(notes) or frame.get("items") or (follow is not None and follow.kind == "ordinal"):
        return None
    return f"tell me about “{_turn_label(notes[index][1])}”", notes[index][0]


def no_such_note(req: _StreamRequest) -> str | None:
    """"the second one" after an answer that used one note and listed nothing: said, never searched for as "second"."""
    index = composer_dialogue.composer_carry.nth_asked(req.question)
    if index is None or req.body.note_ids or not req.history or not (req.history[-1] or {}).get("frame"):
        return None
    frame, notes = _framed_notes(req)
    if not notes or index < len(notes) or frame.get("items") or composer_dialogue.follow_on(req.question, req.history) is not None:
        return None
    #: One note's own list was shown: the second of its lines is meant (L-general-3061).
    return None if ask_item.followed(req.session, req.question, req.history) else composer_dialogue.composer_carry.no_such(index, len(notes))


def _said_plainly_instead(req: _StreamRequest, follow, bound: str) -> bool:  # noqa: ANN001
    """"who am I going with" after an answer binds to that note; when it has no such line the question is the trip note's (F13 a)."""
    plain = composer_dialogue.said_plainly(req.question)
    if follow.kind != "bound" or plain is None or not plain.question.endswith("travelling with") or "going with" in bound:
        return False
    follow.question, follow.kind, follow.note_ids = plain.question, "subject", ()
    return True


def _stem(word: str) -> str:
    """A word without the ending a question gives it: "staying" and "stayed" are "stay"."""
    return re.sub(r"(?<=\w{4})(?:ing|ed|es|s)$", "", word.lower())


def _own_words(asked: list[str], bound: str) -> list[str]:
    """The question's words the bound notes do not hold; a cue ("fast") is never one."""
    # "what room?": the word asked with is never a thing to find elsewhere (L-chat-938)
    # "staying" is held by a note that says "stay near Gion" (audit 1222)
    return [t for t in asked if t.lower() not in bound and not re.search(rf"\b{re.escape(_stem(t))}", bound) and t.lower() not in composer_slots.SLOT_CUES and t.lower() not in ask_focus.SLOT_NOUNS]


def _slot_cue(question: str) -> bool:
    """"how fast", "how long": a cue to read on the note before, not words to find in another note;
    the rewritten question ("how long about banana bread?") is kept, not the bare typed one."""
    return bool(composer_slots.SLOT_CUES.intersection(question.lower().replace("?", " ").split()))


def _visible_elsewhere(session, term: str, ids: list[int], *, titled: bool = False) -> bool:  # noqa: ANN001
    """Whether a visible note outside `ids` holds `term`, or with `titled`, is titled `term` ("Mia")."""
    rows = visible_notes.holding(session, term, limit=25 if titled else 1, besides=ids)
    return any(_turn_label(row.content).lower() == term.lower() for row in rows) if titled else bool(rows)


def _model_follow(req: _StreamRequest):  # noqa: ANN202
    """The follow-on a model's turn is scoped and searched by, though the model reads the question as typed
    (L-chat-637): "what time?" after the mid sem answer is asked of that note, not of every note (L-chat-961)."""
    return carried(req, composer_dialogue.follow_on(req.question, req.history)) if req.history and req.ollama.is_running() else None


def _searched_question(follow, typed: str) -> str:  # noqa: ANN001
    """A correction ("no, the gym one") searches the question it corrects with the note it names (decision 35);
    a follow-on let go by `_framed_scope` searches the turn's own words."""
    return typed if follow is None else f"{follow.question} {follow.prefer}" if follow.prefer else follow.question


def read(req: _StreamRequest, follow, own_window: bool) -> tuple[str, list[int], dict | None]:  # noqa: ANN001
    """The words the turn is searched by, the notes it is bound to ([] for a search), and the frame a model's
    answer keeps when it was read from the framed note, so the next "it" is the same subject (L-chat-961).
    `own_window`: "what did I do today" is its own question, never a follow-on."""
    if own_window:
        return _searched_question(follow, req.question), [], None
    #: A model's turn is scoped and searched by the same follow-on reading the composer's is.
    by_model = _model_follow(req) if follow is None else None
    reading = follow or by_model
    scoped = _cited_scope(req, reading if reading is not None and reading.note_ids else follow)
    return _searched_question(reading, req.question), scoped, (last_frame(req) or None) if scoped and by_model is not None else None


def last_frame(req: _StreamRequest) -> dict:
    """The frame the last answer was sent with (`composer_dialogue.turn_frame`), or {}. A
    reply with no frame between ("are you sure") keeps the one before it (L-chat-479)."""
    return next((t["frame"] for t in reversed((req.history or [])[-3:]) if isinstance((t or {}).get("frame"), dict)), {})
