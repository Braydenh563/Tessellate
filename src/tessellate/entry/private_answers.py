"""A stored answer that quotes what is now private is sealed with it, never deleted (SEC-14, L-general-8440).

An Ask turn or a saved chat reply is held when it named a private note or document (its results, its marks, what was
attached), repeats one of its sentences word for word, however it got there, or is a turn of a quiz or a run through
cards made from it. The question, the person's own words, stays; the answer, its thinking, its steps and its sources
go into one encrypted value beside it with the list of what it quotes, and the reply says why. That value is opened
only by `shown` and `turn_shown`, so every other reader (search, the AI, an export, a sync) has the plain line. When
the last thing an answer quotes is readable again, so is the answer (`release`). One pass does it for a note, a
document or a deck as it is shut away, and once for all that were shut before this was so (`sweep`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import crypto, vault
from tessellate.core.database import AskTurn, Conversation, Document, Entry, Space, Vault, impersonate_workspace
from tessellate.core.database_base import stamp
from tessellate.core.jsontext import json_list
from tessellate.repo import study as repo

#: What an answer says while something it quotes is shut.
HELD = "This answer quotes something private, so it is hidden until your private notes and spaces are unlocked."

#: What an answer an older version emptied says, and one sealed under a key a password reset removed: its words are gone.
PRIVATE_ANSWER_REDACTED = (
    "This answer quoted a note that is now private, so its words were removed. "
    "Ask again to get an answer from what is still readable."
)

#: Where a chat reply keeps its sealed whole, and an Ask turn (`AskTurn.sealed_answer`).
SEALED = "sealed"
#: What a turn's sealed whole is made of.
_TURN = {"answer": HELD, "grounding": "[]", "match_info": "{}", "raw_result_ids": "[]", "connected_ids": "[]"}
#: What stays beside a held reply: who spoke, when, and what it cost.
_KEPT = ("role", "persona", "at", "elapsed_ms", "tokens")

#: This many words of the note in a row, found in an answer, count as a
#: quote: long enough that ordinary phrasing does not trip it, short enough
#: that a clause lifted out of a longer sentence does.
_QUOTE_WORDS = 6

#: How many private notes one pass of `sweep` looks for: their word runs are held in memory together.
_AT_ONCE = 400

#: The run a chat turn belongs to: a question's or a card's head line, or the score line at the end of a quiz
#: (`ai/composer_decks.py`, `ai/composer_study.py`).
_RUN = re.compile(r"\*\*(?:Quiz on|Flashcards from) (.+?)\*\* ·|Quiz finished on \[?\*\*(.+?)\*\*")

#: A card's question in a saved set, and in a reply that lists the cards of a deck it made.
_LISTED = re.compile(r"^\*\*Q:\*\* (.+)$", re.M)


#: A note or a document: ("note", 5). A board is a note.
Ref = tuple[str, int]


@dataclass
class Shut:
    """What is being shut away: its refs, whose each word run is, and whose each question a quiz can put."""

    refs: set[Ref] = field(default_factory=set)
    words: dict[tuple[str, ...], set[Ref]] = field(default_factory=dict)
    questions: dict[str, set[Ref]] = field(default_factory=dict)

    def _add(self, ref: Ref, text: str) -> None:
        self.refs.add(ref)
        for run in _word_runs(text):
            self.words.setdefault(run, set()).add(ref)

    def _asks(self, ref: Ref, questions: list[str]) -> None:
        for question in questions:
            self.questions.setdefault(question, set()).add(ref)

    def add_note(self, entry_id: int, text: str) -> None:
        from tessellate.ai import study

        self._add(("note", entry_id), text)
        self._asks(("note", entry_id), [card.q for card in study.cards(text, facts=True)])

    def add_document(self, document_id: int, title: str, text: str, study_set: bool) -> None:
        """A saved quiz or deck: only its runs are its own, since its cards' words are its notes', which may be open.
        Its questions as they were put, blanks and all."""
        ref = ("document", document_id)
        if study_set:
            self.refs.add(ref)
            self._asks(ref, _LISTED.findall(text))
        else:
            self._add(ref, f"{title}\n{text}")

    def quoted_in(self, text: str) -> set[Ref]:
        return set().union(*(self.words[run] for run in _word_runs(text) if run in self.words)) if self.words else set()

    def asked_in(self, text: str) -> set[Ref]:
        return set().union(*(refs for question, refs in self.questions.items() if question in text))

    def listed_in(self, text: str) -> set[Ref]:
        return set().union(*(self.questions.get(question, set()) for question in _LISTED.findall(text)))


def of_note(entry_id: int, text: str) -> Shut:
    shut = Shut()
    shut.add_note(entry_id, text)
    return shut


def of_document(document: Document) -> Shut:
    shut = Shut()
    shut.add_document(document.id, document.title or "", document.content or "", bool(repo.record_of(document.properties)))
    return shut


def hold(session: Session, shut: Shut) -> int:
    """Seal every answer that quotes it, in whichever space it is kept; how many. What a private space holds is sealed
    with the space, and its answers read its notes, so those stay. The caller holds the key and commits."""
    key = vault.key()
    if key is None:
        return 0
    held = 0
    with impersonate_workspace(session, ""):
        private = select(Space.id).where(Space.is_private.is_(True))
        for turn in session.scalars(select(AskTurn).where(AskTurn.workspace_id.not_in(private))):
            held += _hold_turn(turn, shut, key)
        for conversation in session.scalars(select(Conversation).where(Conversation.workspace_id.not_in(private))):
            held += _hold_replies(conversation, shut, key)
    return held


def release(session: Session, kind: str, ref_id: int) -> int:
    """This note or document is readable again: an answer held for it alone is too, and one held for more waits for
    the rest. How many changed. The caller holds the key and commits."""
    key, ref, freed = vault.key(), (kind, ref_id), 0
    if key is None:
        return 0
    with impersonate_workspace(session, ""):
        for turn in session.scalars(select(AskTurn).where(AskTurn.sealed_answer != "")):
            freed += _let_go(key, ref, turn.sealed_answer, lambda was, value, turn=turn: _put_turn(turn, was, value))
        for conversation in session.scalars(select(Conversation).where(Conversation.messages.contains(f'"{SEALED}"'))):
            messages = json_list(conversation.messages)
            done = sum(_let_go(key, ref, m[SEALED], lambda was, value, m=m: _put_reply(m, was, value)) for m in _held(messages))
            if done:
                conversation.messages = json.dumps(messages)
            freed += done
    return freed


def _let_go(key: bytes, ref: Ref, value: str, put: Callable[[dict, str], None]) -> int:
    refs, was = _open(key, value)
    if ref not in refs:
        return 0
    left = refs - {ref}
    put(was, _seal(key, left, was) if left else "")
    return 1


def sweep(session: Session) -> int:
    """Once per notebook, the answers saved before their note, document or deck was followed into private. The vault's
    row says it is done, so a restored backup is looked through again. The caller holds the key and commits."""
    row, key = session.scalar(select(Vault).limit(1)), vault.key()
    if row is None or key is None or row.answers_checked_at is not None:
        return 0
    held, notes = 0, repo.private_texts(session)
    for at in range(0, len(notes), _AT_ONCE):
        shut = Shut()
        for entry_id, content in notes[at : at + _AT_ONCE]:
            shut.add_note(entry_id, _opened(key, content))
        held += hold(session, shut)
    with impersonate_workspace(session, ""):
        documents = list(session.scalars(select(Document).where(Document.is_private.is_(True))))
    for at in range(0, len(documents), _AT_ONCE):
        shut = Shut()
        for d in documents[at : at + _AT_ONCE]:
            shut.add_document(d.id, _opened(key, d.title), _opened(key, d.content), bool(repo.record_of(_opened(key, d.properties))))
        held += hold(session, shut)
    row.answers_checked_at = stamp()
    return held


# Reading one back ---------------------------------------------------------------------------------------------------


def shown(session: Session, messages: list[dict]) -> list[dict]:
    """A chat's messages as this request may read them: a held reply whole again when everything it quotes is open
    here, with `stand_in`, what the next question tells the AI in its place."""
    return [_shown_reply(session, m) if isinstance(m, dict) and m.get(SEALED) else m for m in messages]


def _shown_reply(session: Session, message: dict) -> dict:
    beside = {k: v for k, v in message.items() if k not in (SEALED, "redacted")}
    was = _readable(session, message[SEALED])
    if was is None:
        return beside
    return {**beside, **was, "stand_in": HELD} if was else {**beside, "content": PRIVATE_ANSWER_REDACTED}


class TurnShown:
    """An Ask turn as this request may read it: what the history routes read, in place of the row."""

    def __init__(self, turn: AskTurn, was: dict | None) -> None:
        self._turn, self.opened = turn, bool(was)
        self._was = {"answer": PRIVATE_ANSWER_REDACTED} if was == {} else was or {}

    def __getattr__(self, name: str):  # noqa: ANN204
        return self._was[name] if name in self._was else getattr(self._turn, name)


def turn_shown(session: Session, turn: AskTurn) -> TurnShown:
    return TurnShown(turn, _readable(session, turn.sealed_answer) if turn.sealed_answer else None)


def _readable(session: Session, value: str) -> dict | None:
    """What was sealed; None while this request may not read it, {} when no key opens it any more."""
    key = vault.key()
    if key is None:
        return None
    refs, was = _open(key, value)
    return None if _shut_here(session, refs) else was


def _shut_here(session: Session, refs: set[Ref]) -> bool:
    """Whether one of these is in a private space this request has not opened, or is gone while one is shut."""
    shut = set(session.info.get("sealed_workspaces") or ())
    if not shut:
        return False
    conn, homes = session.connection(), []
    for kind, model in (("note", Entry), ("document", Document)):
        ids, table = {i for k, i in refs if k == kind}, model.__table__
        found = conn.execute(select(table.c.id, table.c.workspace_id).where(table.c.id.in_(ids))).all() if ids else []
        homes += [home for _, home in found]
        if len(found) < len(ids):
            return True
    return not shut.isdisjoint(homes)


class StillHeld(RuntimeError):
    """A change to a reply whose words this request may not read."""


def change(session: Session, message: dict, how: Callable[[dict], None]) -> None:
    """Change one stored chat reply in place; a held one is opened, changed and sealed again."""
    value = message.get(SEALED)
    if not value:
        how(message)
        return
    was = _readable(session, value)
    if not was:
        raise StillHeld
    how(was)
    key = vault.key()
    message[SEALED] = _seal(key, _open(key, value)[0], was)


def rekey(session: Session, swap: Callable[[str], str]) -> None:
    """Every held answer onto the vault's new key (`manager_private.rekey_private_extras`)."""
    with impersonate_workspace(session, ""):
        for turn in session.scalars(select(AskTurn).where(AskTurn.sealed_answer != "")):
            turn.sealed_answer = swap(turn.sealed_answer)
        for conversation in session.scalars(select(Conversation)):
            messages = json_list(conversation.messages)
            held = _held(messages)
            for message in held:
                message[SEALED] = swap(message[SEALED])
            if held:
                conversation.messages = json.dumps(messages)
    session.flush()


# The sealed whole ---------------------------------------------------------------------------------------------------


def _seal(key: bytes, refs: set[Ref], was: dict) -> str:
    return crypto.encrypt(key, json.dumps({"quotes": sorted(refs), "was": was}, ensure_ascii=False))


def _open(key: bytes, value: str) -> tuple[set[Ref], dict]:
    """What it quotes and the answer; nothing when it was sealed under a key a password reset removed."""
    text = _opened(key, value)
    if not text:
        return set(), {}
    whole = json.loads(text)
    return {(kind, int(ref_id)) for kind, ref_id in whole["quotes"]}, whole["was"]


def _opened(key: bytes, value: str | None) -> str:
    """The words, or none when they were sealed under a key a password reset removed."""
    if not crypto.is_encrypted(value or ""):
        return value or ""
    try:
        return crypto.decrypt(key, value)
    except crypto.DecryptionError:
        return ""


def _held(messages: list) -> list[dict]:
    return [m for m in messages if isinstance(m, dict) and crypto.is_encrypted(m.get(SEALED) or "")]


def _put_turn(turn: AskTurn, was: dict, value: str) -> None:
    turn.sealed_answer = value
    for name, stand_in in _TURN.items():
        setattr(turn, name, stand_in if value else was[name])


def _put_reply(message: dict, was: dict, value: str) -> None:
    kept = {k: message[k] for k in _KEPT if k in message}
    message.clear()
    message.update({**kept, "content": HELD, "redacted": True, SEALED: value} if value else {**kept, **was})


# Finding what quotes it ---------------------------------------------------------------------------------------------


def _word_runs(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", (text or "").lower())
    return {tuple(words[i : i + _QUOTE_WORDS]) for i in range(len(words) - _QUOTE_WORDS + 1)}


#: The kinds of row that are a document, in an answer's sources and refs.
_DOCUMENTS = frozenset({"document", "diagram", "code"})
_NOTES = frozenset({"", "note", "board", "map"})


def _ref_of(item: object) -> Ref | None:
    """The note or document one item of a stored answer's bookkeeping names: a plain id, "document:documents:7", or a
    row by its kind and its `id`, `note_id` or `entry_id`."""
    if isinstance(item, int) and not isinstance(item, bool):
        return "note", item
    if isinstance(item, str):
        kind, _, rest = item.partition(":")
        number = rest.rpartition(":")[2]
        return ("document", int(number)) if kind in _DOCUMENTS and number.isdigit() else None
    if not isinstance(item, dict):
        return None
    kind = str(item.get("kind") or "")
    named = next((item[k] for k in ("id", "note_id", "entry_id") if isinstance(item.get(k), int)), None)
    if named is None or kind not in _DOCUMENTS | _NOTES:
        return None
    return ("document" if kind in _DOCUMENTS else "note"), named


def _refs_in(*lists: list | None) -> set[Ref]:
    return {ref for held in lists for item in held or [] if (ref := _ref_of(item)) is not None}


def _hold_turn(turn: AskTurn, shut: Shut, key: bytes) -> int:
    """1 when this Ask turn quotes it and is held for it now, else 0."""
    refs, was = _open(key, turn.sealed_answer) if turn.sealed_answer else (set(), {name: getattr(turn, name) for name in _TURN})
    if not was:
        return 0
    quoted = shut.refs & _refs_in(*(json_list(was[name]) for name in ("raw_result_ids", "connected_ids", "grounding")))
    quoted |= shut.quoted_in(" ".join(was[name] or "" for name in ("answer", "grounding", "match_info")))
    if quoted <= refs:
        return 0
    _put_turn(turn, was, _seal(key, refs | quoted, was))
    return 1


def _with_their_runs(replies: list[tuple], shut: Shut) -> list[tuple[dict, dict, set[Ref]]]:
    """Each reply that is its own, or a turn of a run that one of its replies or its set's questions is in, and what
    of it each quotes."""
    tied: dict[str, set[Ref]] = {}
    for _message, was, quoted, runs in replies:
        whose = quoted | (shut.asked_in(str(was.get("content"))) if runs else set())
        for run in runs if whose else ():
            tied.setdefault(run, set()).update(whose)
    found = ((message, was, quoted.union(*(tied.get(run, set()) for run in runs))) for message, was, quoted, runs in replies)
    return [reply for reply in found if reply[2]]


def _quoting_replies(messages: list, shut: Shut, key: bytes) -> list[tuple[dict, dict, set[Ref]]]:
    """The assistant replies that name or quote it, and every turn of a quiz or a run through cards that does: its
    later turns name no note, and "The answer was: Paris" is too short to be found as a quote."""
    replies, asked_with = [], set()  # (the reply, its words, what of it they quote, the runs it is a turn of)
    for message in (m for m in messages if isinstance(m, dict)):
        if message.get("role") == "user":
            documents = [f"document::{i}" for i in message.get("document_ids") or []]
            asked_with = shut.refs & _refs_in(message.get("note_ids"), message.get("board_ids"), documents)
        elif message.get("role") == "assistant" and (was := _whole(message, key)):
            text = str(was.get("content") or "")
            runs = {(quiz or finished).casefold() for quiz, finished in _RUN.findall(text)}
            named = shut.refs & _refs_in(was.get("raw_results"), was.get("connected_ids"), was.get("sentence_grounding"))
            quoted = asked_with | named | shut.listed_in(text) | shut.quoted_in(json.dumps(was, ensure_ascii=False))
            replies.append((message, was, quoted, runs))
    return _with_their_runs(replies, shut)


def _whole(message: dict, key: bytes) -> dict:
    """The reply as it was said, a held one opened; nothing for one whose words are gone."""
    if message.get(SEALED):
        return _open(key, message[SEALED])[1]
    return {} if message.get("redacted") else dict(message)


def _hold_replies(conversation: Conversation, shut: Shut, key: bytes) -> int:
    """How many replies in this conversation are held for it now."""
    messages, held = json_list(conversation.messages), 0
    for message, was, quoted in _quoting_replies(messages, shut, key):
        refs = _open(key, message[SEALED])[0] if message.get(SEALED) else set()
        if not quoted <= refs:
            _put_reply(message, was, _seal(key, refs | quoted, was))
            held += 1
    if held:
        conversation.messages = json.dumps(messages)
    return held
