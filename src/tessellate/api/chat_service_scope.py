"""Which notes a chat turn is bound to, and the words it is searched by.

A follow-on ("what time?", "who is it with") is read against the frame the last answer was sent with
(`ai/composer_dialogue.follow_on`); the ids are client input, so each is read again here. The same
reading scopes a model's turn (L-chat-961, CHAT_PLAN decision 75).
"""

from __future__ import annotations

from tessellate.ai import ask_focus, composer_dialogue, composer_slots
from tessellate.api.chat_extra import _turn_label
from tessellate.api.chat_request import _StreamRequest
from tessellate.repo import visible_notes


def _cited_scope(req: _StreamRequest, follow) -> list[int]:  # noqa: ANN001
    """The note the last answer led with, when this question only leans on it
    ("when is it", "how much does it cost", "what time", "what did we decide
    about it": audit 1030 Z53). It is read like an open note: the follow-on
    keeps its subject, and the slot runs on that note rather than on
    whichever note best matches the bare words."""
    if follow is not None and follow.note_ids and not req.body.note_ids:
        return _framed_scope(req, follow)
    objects = ((req.history or [{}])[-1].get("objects") or []) if req.history else []
    if not objects or req.body.note_ids or (follow is not None and follow.kind != "pronoun") or not composer_dialogue.refers_back(req.question):
        return []
    label = str(objects[0]).strip().lower()
    rows = visible_notes.holding(req.session, label, limit=25)
    return [row.id for row in rows if _turn_label(row.content).lower() == label][:1]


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


def _said_plainly_instead(req: _StreamRequest, follow, bound: str) -> bool:  # noqa: ANN001
    """"who am I going with" after an answer binds to that note; when it has no such line the question is the trip note's (F13 a)."""
    plain = composer_dialogue.said_plainly(req.question)
    if follow.kind != "bound" or plain is None or not plain.question.endswith("travelling with") or "going with" in bound:
        return False
    follow.question, follow.kind, follow.note_ids = plain.question, "subject", ()
    return True


def _own_words(asked: list[str], bound: str) -> list[str]:
    """The question's words the bound notes do not hold; a cue ("fast") is never one."""
    # "what room?": the word asked with is never a thing to find elsewhere (L-chat-938)
    return [t for t in asked if t.lower() not in bound and t.lower() not in composer_slots.SLOT_CUES and t.lower() not in ask_focus.SLOT_NOUNS]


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
    return composer_dialogue.follow_on(req.question, req.history) if req.history and req.ollama.is_running() else None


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
