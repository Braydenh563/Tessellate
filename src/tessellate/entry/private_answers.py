"""A stored answer that quotes what is now private is sealed with it, never deleted (SEC-14, L-general-8440).

An Ask turn or a saved chat reply is held when it named or linked a private note, document, goal, reminder or contact
(its results, its marks, what was attached), repeats one of its sentences word for word or a goal's, step's, reminder's
or contact's name, however it got there, or is a turn of a quiz or a run through cards made from a note. The question, the person's own words, stays; the answer, its thinking, its steps and its sources
go into one encrypted value beside it with the list of what it quotes, and the reply says why. That value is opened
only by `shown` and `turn_shown`, so every other reader (search, the AI, an export, a sync) has the plain line. When
the last thing an answer quotes is readable again, so is the answer (`release`). One pass does it for a note, a
document or a deck as it is shut away (a goal, reminder or contact as its row is sealed or opened), one over every chat
or question as it is written, for whatever is private then (both `_on_flush`), and once for all that were shut before
this was so (`sweep`). A chat's title that quotes is kept the same way, a stand-in in its place (`title_of`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import String, inspect, select, text, update
from sqlalchemy.orm import Session, object_session
from sqlalchemy.orm.attributes import flag_modified

from tessellate.core.session_events import on_session
from tessellate.core import crypto, task_line, vault
from tessellate.core.database import (
    AskTurn,
    Contact,
    ContactInteraction,
    Conversation,
    Document,
    Entry,
    Goal,
    GoalItem,
    Reminder,
    Space,
    Vault,
    impersonate_workspace,
)
from tessellate.core.database_base import SealMe, stamp
from tessellate.core.jsontext import json_list
from tessellate.repo import study as repo

#: What an answer says while something it quotes is shut.
HELD = "This answer quotes something private, so it is hidden until your private notes and spaces are unlocked."

#: What an answer an older version emptied says, and one sealed under a key a password reset removed: its words are gone.
PRIVATE_ANSWER_REDACTED = (
    "This answer quoted a note that is now private, so its words were removed. "
    "Ask again to get an answer from what is still readable."
)

#: What a chat is called while its own title quotes something shut.
TITLE_HELD = "Chat with a private answer"

#: Where a chat reply keeps its sealed whole, and an Ask turn (`AskTurn.sealed_answer`).
SEALED = "sealed"
#: What a turn's sealed whole is made of.
_TURN = {"answer": HELD, "grounding": "[]", "match_info": "{}", "raw_result_ids": "[]", "connected_ids": "[]"}
#: What stays beside a held reply: who spoke, when, what it cost, and the page's own name for the turn.
_KEPT = ("role", "persona", "at", "elapsed_ms", "tokens", "turn_key")

#: This many words of the note in a row, found in an answer, count as a
#: quote: long enough that ordinary phrasing does not trip it, short enough
#: that a clause lifted out of a longer sentence does.
_QUOTE_WORDS = 6

#: How many private notes one pass of `sweep` looks for: their word runs are held in memory together.
_AT_ONCE = 400

#: `session.info` key: the rows this module itself changed, which the next flush must not look through again.
_OWN = "private_answers_own"

#: The run a chat turn belongs to: a question's or a card's head line, or the score line at the end of a quiz
#: (`ai/composer_decks.py`, `ai/composer_study.py`).
_RUN = re.compile(r"\*\*(?:Quiz on|Flashcards from) (.+?)\*\* ·|Quiz finished on \[?\*\*(.+?)\*\*")

#: A card's question in a saved set, and in a reply that lists the cards of a deck it made.
_LISTED = re.compile(r"^\*\*Q:\*\* (.+)$", re.M)


#: What an answer can quote: ("note", 5), ("goal", 2). A board is a note.
Ref = tuple[str, int]


@dataclass(frozen=True)
class Kept:
    """A sealed row an answer can quote: whose ref it is, which columns name it and which are its words."""

    kind: str
    owner: str
    names: tuple[str, ...]
    words: tuple[str, ...]


#: A step goes with its goal and a log line with its contact.
_KEPT_ROWS = {
    Goal: Kept("goal", "id", ("title",), ("title", "history")),
    GoalItem: Kept("goal", "goal_id", ("text",), ("text",)),
    Reminder: Kept("reminder", "id", ("text",), ("text",)),
    Contact: Kept("contact", "id", ("name",), ("name", "description", "details", "fields")),
    ContactInteraction: Kept("contact", "contact_id", (), ("text",)),
}

#: A name this long, of two words or more, is found wherever an answer says it. A shorter or one-word one would be
#: found in ordinary talk: it counts when the answer names it as an item (`_ITEM`), links it or its tool read it.
_NAME_CHARS = 6

#: Where an answer names something as an item: bold, in quotes, a link's words, or the head of a list line.
_ITEM = re.compile(r'\*\*([^*\n]+)\*\*|__([^_\n]+)__|“([^”\n]+)”|"([^"\n]+)"|\[([^\]\n]+)\]\('
                   rf"|^[ \t]*(?:[-*+•]|\d+[.)])[ \t]+(?:(?:{task_line.BOX}|\[\])[ \t]*)?([^\n]+)", re.M)
#: Where a list line's item ends and what is said about it begins.
_AFTER_ITEM = re.compile(r"\s*(?:[(:,;]|\.\s|\s[-\u2013\u2014]\s)")

#: A title this long, of three words or more, found word for word in what is private, quotes it.
_TITLE_CHARS = 12

#: Words a title shares with any answer, which say nothing of what it drew on.
_ANY_TITLE = frozenset("about after again also been chat does from have just like more much need notes some than that "
                       "them then there they this today what when where which will with your".split())

#: The links an answer makes to what it quotes.
_LINKED = re.compile(r"#/(notes/goals|notes|docs|reminders|library/contacts)/(\d+)")
_LINK_KIND = {"notes/goals": "goal", "notes": "note", "docs": "document", "reminders": "reminder", "library/contacts": "contact"}


@dataclass
class Shut:
    """What is being shut away: its refs, whose each word run is, and whose each question a quiz can put."""

    refs: set[Ref] = field(default_factory=set)
    words: dict[tuple[str, ...], set[Ref]] = field(default_factory=dict)
    questions: dict[str, set[Ref]] = field(default_factory=dict)
    #: The only word runs worth keeping, when what will be looked through is known: the whole notebook's private
    #: words would not all be held in memory for one chat.
    wanted: set[tuple[str, ...]] | None = None
    #: Names found whole, however short: " narwhal errand ".
    names: dict[str, set[Ref]] = field(default_factory=dict)
    #: Every name, found only where an answer names it as an item: "chemotherapy".
    items: dict[str, set[Ref]] = field(default_factory=dict)
    #: Each text as its words in a row, for a title shorter than a quoted run.
    said: list[tuple[str, Ref]] = field(default_factory=list)

    def _add(self, ref: Ref, text: str) -> None:
        self.refs.add(ref)
        self.said.append((f" {' '.join(_words(text))} ", ref))
        runs = _word_runs(text)
        for run in runs if self.wanted is None else runs & self.wanted:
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

    def add_row(self, model: type, owner: int, values: dict[str, str]) -> None:
        """A goal, step, reminder, contact or log line, by its plain columns."""
        kept = _KEPT_ROWS[model]
        ref = (kept.kind, owner)
        self._add(ref, "\n".join(values.get(name) or "" for name in kept.words))
        for name in [values.get(n) or "" for n in kept.names] + _detail_values(values.get("details")):
            said = " ".join(_words(name))
            if said:
                self.items.setdefault(said, set()).add(ref)
            if " " in said and len(said) >= _NAME_CHARS:
                self.names.setdefault(f" {said} ", set()).add(ref)

    def quoted_in(self, text: str) -> set[Ref]:
        found = {(_LINK_KIND[at], int(number)) for at, number in _LINKED.findall(text)} & self.refs
        for run in _word_runs(text) if self.words else ():
            found |= self.words.get(run, set())
        if self.names:
            said = f" {' '.join(_words(text))} "
            found.update(*(refs for name, refs in self.names.items() if name in said))
        return found

    def itemised_in(self, text: str) -> set[Ref]:
        """What `text` (as written, not as JSON) names as an item."""
        found: set[Ref] = set()
        for marked in _ITEM.finditer(text) if self.items else ():
            head = marked[marked.lastindex]
            if marked.lastindex == _ITEM.groups:
                head = _AFTER_ITEM.split(head, maxsplit=1)[0]
            found |= self.items.get(" ".join(_words(head)), set())
        return found

    def titled_in(self, title: str) -> set[Ref]:
        words = _words(title)
        phrase = " ".join(words)
        found = self.quoted_in(title) | self.items.get(phrase, set())
        if len(words) >= 3 and len(phrase) >= _TITLE_CHARS:
            found |= {ref for said, ref in self.said if f" {phrase} " in said}
        return found

    def asked_in(self, text: str) -> set[Ref]:
        return set().union(*(refs for question, refs in self.questions.items() if question in text))

    def listed_in(self, text: str) -> set[Ref]:
        return set().union(*(self.questions.get(question, set()) for question in _LISTED.findall(text)))


def _detail_values(details: str | None) -> list[str]:
    """A contact's phone numbers, addresses and the rest, each found as a name is."""
    return [str(item.get("value") or "") for item in json_list(details or "[]") if isinstance(item, dict)]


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
            held += _hold_turn(session, turn, shut, key)
        for conversation in session.scalars(select(Conversation).where(Conversation.workspace_id.not_in(private))):
            held += _hold_replies(session, conversation, shut, key)
    return held


def _ours(session: Session, row: AskTurn | Conversation) -> None:
    #: Sealing is no change to the chat: its date stands, or the other device's copy would read as the older one.
    if isinstance(row, Conversation) and row not in session.new and row.updated_at is not None:
        flag_modified(row, "updated_at")
    session.info.setdefault(_OWN, set()).add(row)


def release(session: Session, kind: str, ref_id: int) -> int:
    """This note or document is readable again: an answer held for it alone is too, and one held for more waits for
    the rest. How many changed. The caller holds the key and commits."""
    key, ref, freed = vault.key(), (kind, ref_id), 0
    if key is None:
        return 0
    with impersonate_workspace(session, ""):
        for turn in session.scalars(select(AskTurn).where(AskTurn.sealed_answer != "")):
            done = _let_go(key, ref, turn.sealed_answer, lambda was, value, turn=turn: _put_turn(turn, was, value))
            if done:
                _ours(session, turn)
            freed += done
        held_here = Conversation.messages.contains(f'"{SEALED}"') | (Conversation.sealed_title != "")
        for conversation in session.scalars(select(Conversation).where(held_here)):
            messages = json_list(conversation.messages)
            named = _let_go(key, ref, conversation.sealed_title, lambda was, value, c=conversation: _put_title(c, was, value))
            if named:
                _ours(session, conversation)
            freed += named
            done = sum(_let_go(key, ref, m[SEALED], lambda was, value, m=m: _put_reply(m, was, value)) for m in _held(messages))
            if done:
                conversation.messages = json.dumps(messages)
                _ours(session, conversation)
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
    owned = Shut()
    _add_kept(session, key, owned)
    held += hold(session, owned)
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
    here, with `stand_in`, what the next question tells the AI in its place; one still hidden says `shut`."""
    return [_shown_reply(session, m) if isinstance(m, dict) and m.get(SEALED) else m for m in messages]


def _shown_reply(session: Session, message: dict) -> dict:
    beside = {k: v for k, v in message.items() if k not in (SEALED, "redacted")}
    was = _readable(session, message[SEALED])
    if was is None:
        return {**beside, "shut": True}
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
    for kind, model in _MODELS.items():
        ids, table = {i for k, i in refs if k == kind}, model.__table__
        found = conn.execute(select(table.c.id, table.c.workspace_id).where(table.c.id.in_(ids))).all() if ids else []
        homes += [home for _, home in found]
        if len(found) < len(ids):
            return True
    return not shut.isdisjoint(homes)


def unreadable(session: Session, messages: list) -> bool:
    """Whether one of these holds an answer this request may not read. One no key opens any more has nothing to lose."""
    return any(_readable(session, m[SEALED]) is None for m in _held(messages))


def title_of(conversation: Conversation) -> str:
    """A chat's title as this request may read it: what the lists of chats show, in place of the row's."""
    if not conversation.sealed_title:
        return conversation.title
    was = _readable(object_session(conversation), conversation.sealed_title)
    return was["title"] if was else conversation.title


def title_is_shut(conversation: Conversation) -> bool:
    """Whether its real title is one this request cannot read: not to be named over by the app itself."""
    return bool(conversation.sealed_title) and _readable(object_session(conversation), conversation.sealed_title) is None


def copied_title(conversation: Conversation, suffix: str) -> tuple[str, str]:
    """(`title`, `sealed_title`) for a copy of a chat whose title is held: still held, the suffix inside it."""
    key = vault.key()
    refs, was = _open(key, conversation.sealed_title) if key is not None else (set(), {})
    if not was:
        return TITLE_HELD, conversation.sealed_title
    return TITLE_HELD, _seal(key, refs, {"title": f"{was['title']} ({suffix})"[:120]})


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


def brought(value: str, peer_key: bytes, translate: Callable[[Ref], Ref], words: Callable[[dict], dict]) -> str | None:
    """A sealed value from a paired computer, sealed again under this one's key with what it quotes named by this
    one's numbers. None while this notebook is shut; a value neither key opens stays as it came."""
    key = vault.key()
    if key is None:
        return None
    if _opened(key, value):
        return value
    refs, was = _open(peer_key, value)
    return _seal(key, {translate(ref) for ref in refs}, words(was)) if was else value


def said_in(value: str) -> str:
    """The words inside a sealed value, or the value itself while they cannot be read: what two copies are compared by."""
    key = vault.key()
    was = _open(key, value)[1] if value and key is not None else {}
    return json.dumps(was, sort_keys=True, ensure_ascii=False) if was else value


def rekey(session: Session, swap: Callable[[str], str]) -> None:
    """Every held answer onto the vault's new key (`manager_private.rekey_private_extras`)."""
    with impersonate_workspace(session, ""):
        for turn in session.scalars(select(AskTurn).where(AskTurn.sealed_answer != "")):
            turn.sealed_answer = swap(turn.sealed_answer)
        for conversation in session.scalars(select(Conversation)):
            if conversation.sealed_title:
                conversation.sealed_title = swap(conversation.sealed_title)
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


def _put_title(conversation: Conversation, was: dict, value: str) -> None:
    conversation.sealed_title = value
    conversation.title = TITLE_HELD if value else was["title"]


# Finding what quotes it ---------------------------------------------------------------------------------------------


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", (text or "").lower())


def _word_runs(text: str) -> set[tuple[str, ...]]:
    words = _words(text)
    return {tuple(words[i : i + _QUOTE_WORDS]) for i in range(len(words) - _QUOTE_WORDS + 1)}


#: The kinds of row that are a document, in an answer's sources and refs.
_DOCUMENTS = frozenset({"document", "diagram", "code"})
_NOTES = frozenset({"", "note", "board", "map"})
_ROWS = frozenset({"goal", "reminder", "contact"})
_MODELS = {"note": Entry, "document": Document, "goal": Goal, "reminder": Reminder, "contact": Contact}


def _ref_of(item: object) -> Ref | None:
    """What one item of a stored answer's bookkeeping names: a plain id (a note), "document:documents:7", or a row by
    its kind and its `id`, `note_id` or `entry_id`."""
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
    if named is None or kind not in _DOCUMENTS | _NOTES | _ROWS:
        return None
    if kind in _ROWS:
        return kind, named
    return ("document" if kind in _DOCUMENTS else "note"), named


def _refs_in(*lists: list | None) -> set[Ref]:
    return {ref for held in lists for item in held or [] if (ref := _ref_of(item)) is not None}


def _hold_turn(session: Session, turn: AskTurn, shut: Shut, key: bytes) -> int:
    """1 when this Ask turn quotes it and is held for it now, else 0."""
    refs, was = _open(key, turn.sealed_answer) if turn.sealed_answer else (set(), {name: getattr(turn, name) for name in _TURN})
    if not was:
        return 0
    quoted = shut.refs & _refs_in(*(json_list(was[name]) for name in ("raw_result_ids", "connected_ids", "grounding")))
    quoted |= shut.quoted_in(" ".join(was[name] or "" for name in ("answer", "grounding", "match_info")))
    quoted |= shut.itemised_in(was["answer"] or "")
    if quoted <= refs:
        return 0
    _put_turn(turn, was, _seal(key, refs | quoted, was))
    _ours(session, turn)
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
            asked_with = shut.refs & _refs_in(message.get("note_ids"), message.get("board_ids"), documents, message.get("thing_refs"))
        elif message.get("role") == "assistant" and (was := _whole(message, key)):
            text = str(was.get("content") or "")
            runs = {(quiz or finished).casefold() for quiz, finished in _RUN.findall(text)}
            quoted = asked_with | shut.listed_in(text) | _said_quotes(was, shut)
            replies.append((message, was, quoted, runs))
    return _with_their_runs(replies, shut)


def _said_quotes(was: dict, shut: Shut) -> set[Ref]:
    """What one reply names or quotes: its sources, what its tools read, its words and its earlier versions'."""
    versions = was.get("versions") or []
    read = [tool.get("read") for tool in was.get("tools") or [] if isinstance(tool, dict)]
    sources = [was.get(name) for name in ("raw_results", "connected_ids", "sentence_grounding")]
    named = shut.refs & _refs_in(*sources, *(v.get("sources") for v in versions), *read)
    said = (was.get("content"), *(v.get("text") for v in versions))
    return named.union(shut.quoted_in(json.dumps(was, ensure_ascii=False)), *(shut.itemised_in(str(one)) for one in said))


def _whole(message: dict, key: bytes) -> dict:
    """The reply as it was said, a held one opened; nothing for one whose words are gone."""
    if message.get(SEALED):
        return _open(key, message[SEALED])[1]
    return {} if message.get("redacted") else dict(message)


def _title_quotes(title: str, messages: list, shut: Shut, key: bytes, held: bool) -> set[Ref]:
    """What a chat's title quotes. The person's own question is theirs to read; any other title of a chat with a held
    reply that takes a word from that reply is a short paraphrase of it, which no run of words would find."""
    asked = [m for m in messages if isinstance(m, dict) and m.get("role") == "user"]
    asked = f" {' '.join(word for m in asked for word in _words(str(m.get('content'))))} "
    words = _words(title)
    if f" {' '.join(words)} " in asked:
        return set()
    own = {w for w in words if len(w) > 3 and w not in _ANY_TITLE and f" {w} " not in asked}
    quoted = shut.titled_in(title)
    quoted |= _figures_from(own, messages, shut, key)
    drawn = _drawn_on(own, messages, key)
    #: Its own refs only: of what those replies quote, what has one of the title's words itself, when any can be told.
    spoken = _saying(own, drawn, shut)
    #: `held`: it has refs already, and a later note with none of its words adds none.
    return quoted | (spoken or (set() if quoted or held else drawn))


def _figures_from(words: set[str], messages: list, shut: Shut, key: bytes) -> set[Ref]:
    """A figure nobody typed ("PIN 4417") is the note's, though the reply's own words leave it out."""
    figures = {w for w in words if w.isdigit()}
    return _saying(figures, set().union(*(_open(key, m[SEALED])[0] for m in _held(messages))), shut) if figures else set()


def _drawn_on(words: set[str], messages: list, key: bytes) -> set[Ref]:
    """What the held replies that say one of these words quote."""
    held = (_open(key, message[SEALED]) for message in _held(messages))
    return set().union(*(refs for refs, was in held if words.intersection(_words(str(was.get("content"))))))


def _saying(words: set[str], refs: set[Ref], shut: Shut) -> set[Ref]:
    """Which of these have one of the words in their own text."""
    return {ref for said, ref in shut.said if ref in refs and any(f" {word} " in said for word in words)}


def _hold_title(conversation: Conversation, messages: list, shut: Shut, key: bytes) -> int:
    """1 when the title quotes it and is held for it now, else 0."""
    refs, was = _open(key, conversation.sealed_title) if conversation.sealed_title else (set(), {"title": conversation.title})
    if not was:
        return 0
    quoted = _title_quotes(was["title"] or "", messages, shut, key, bool(refs))
    if quoted <= refs:
        return 0
    _put_title(conversation, was, _seal(key, refs | quoted, was))
    return 1


def _hold_replies(session: Session, conversation: Conversation, shut: Shut, key: bytes) -> int:
    """How many replies (and the title) in this conversation are held for it now."""
    messages, held = json_list(conversation.messages), 0
    for message, was, quoted in _quoting_replies(messages, shut, key):
        refs = _open(key, message[SEALED])[0] if message.get(SEALED) else set()
        if not quoted <= refs:
            _put_reply(message, was, _seal(key, refs | quoted, was))
            held += 1
    if held:
        conversation.messages = json.dumps(messages)
    held += _hold_title(conversation, messages, shut, key)
    if held:
        _ours(session, conversation)
    return held


# What is written ----------------------------------------------------------------------------------------------------


def carry(session: Session, replaced: list, reply: dict) -> None:
    """`reply` takes the place of `replaced` and keeps their words as its earlier versions, so what they quoted it
    quotes: a version too short to be found by its words is held all the same."""
    key = vault.key()
    if key is None or not reply.get("versions"):
        return
    refs = set().union(*(_open(key, m[SEALED])[0] for m in _held(replaced)))
    if refs:
        _put_reply(reply, dict(reply), _seal(key, refs, dict(reply)))


def private_now(session: Session, texts: list[str]) -> Shut:
    """What is private at this moment, as far as `texts` could quote it."""
    key = vault.key()
    shut = Shut(wanted=set().union(*(_word_runs(one) for one in texts)))
    if key is None:
        return shut
    #: A quiz's questions are costly to draw from every note, and only a run through cards can ask one.
    asks = any(_RUN.search(one) or "**Q:**" in one for one in texts)
    for entry_id, content in repo.private_texts(session):
        if asks:
            shut.add_note(entry_id, _opened(key, content))
        else:
            shut._add(("note", entry_id), _opened(key, content))
    documents = text("SELECT id, title, content, properties FROM documents WHERE is_private = 1")
    for document_id, title, content, properties in session.connection().execute(documents):
        study_set = bool(repo.record_of(_opened(key, properties)))
        shut.add_document(document_id, _opened(key, title), _opened(key, content), study_set)
    _add_kept(session, key, shut)
    return shut


def _add_kept(session: Session, key: bytes, shut: Shut) -> None:
    """Every goal, step, reminder, contact and log line sealed on disk: what is private is what is sealed."""
    for model, kept in _KEPT_ROWS.items():
        table = model.__table__.name
        columns = (kept.owner, *dict.fromkeys((*kept.names, *kept.words)))
        sealed = f"SELECT {', '.join(columns)} FROM {table} WHERE {columns[1]} LIKE '{crypto.PREFIX}%'"
        for owner, *values in session.connection().execute(text(sealed)):
            shut.add_row(model, owner, {name: _opened(key, value) for name, value in zip(columns[1:], values, strict=True)})


def _turned(session: Session) -> tuple[Shut, set[Ref]]:
    """The goals, reminders and contacts this flush seals that were plain, and those it writes plain that were sealed:
    a space joined, a switch of their own, a note's reminder, by whichever route."""
    shut, opened = Shut(), set()
    for row in session.dirty:
        kept = _KEPT_ROWS.get(type(row))
        if kept is None or not inspect(row).attrs[kept.words[0]].history.has_changes():
            continue
        table = row.__table__.c
        stored = session.connection().execute(select(table[kept.words[0]].cast(String)).where(table.id == row.id)).scalar()
        sealing = isinstance(getattr(row, kept.words[0]), SealMe)
        if sealing and not crypto.is_encrypted(stored or ""):
            columns = dict.fromkeys((*kept.names, *kept.words))
            shut.add_row(type(row), getattr(row, kept.owner), {name: str(getattr(row, name) or "") for name in columns})
        elif not sealing and crypto.is_encrypted(stored or ""):
            opened.add((kept.kind, getattr(row, kept.owner)))
    return shut, opened


def _written(session: Session, model: type, *names: str) -> list:
    """The rows of this flush that are new, or whose `names` changed, less the ones this module changed."""
    own = session.info.get(_OWN) or set()
    rows = [row for row in (*session.new, *session.dirty) if isinstance(row, model) and row not in own]
    return [row for row in rows if row in session.new or any(inspect(row).attrs[n].history.has_changes() for n in names)]


def _renamed(chat: Conversation) -> None:
    """A title written over a held one is the chat's title now: what was sealed for the old one goes with it. A sync
    or an Undo writes both at once, and both stand."""
    attrs = inspect(chat).attrs
    written = attrs["title"].history.has_changes() and not attrs["sealed_title"].history.has_changes()
    if chat.sealed_title and chat.title != TITLE_HELD and written:
        chat.sealed_title = ""


@on_session("before_flush")
def _on_flush(session, flush_context, instances):  # noqa: ANN001, ANN202
    """Whichever route writes a chat or a question (asked again, followed up, restored, synced, imported), it is
    looked through for what is private now, before it reaches the disk."""
    chats = _written(session, Conversation, "messages", "title")
    turns = _written(session, AskTurn, "answer")
    session.info.pop(_OWN, None)
    for chat in chats:
        _renamed(chat)
    with session.no_autoflush:
        shut, opened = _turned(session)
        if shut.refs:
            hold(session, shut)
        for ref in opened:
            release(session, *ref)
        if not (chats or turns):
            return
        key = vault.key()
        if key is None:
            #: Nothing can be sealed now: every saved answer is looked through again at the next unlock.
            session.connection().execute(update(Vault).values(answers_checked_at=None))
            return
        _hold_written(session, chats, turns, key)
    session.info.pop(_OWN, None)


def _words_of(chats: list, turns: list) -> list[str]:
    said = [json.dumps(json_list(c.messages), ensure_ascii=False) for c in chats] + [c.title or "" for c in chats]
    return said + [" ".join(getattr(t, name) or "" for name in ("answer", "grounding", "match_info")) for t in turns]


def _hold_written(session: Session, chats: list, turns: list, key: bytes) -> None:
    sealed_spaces = set(session.scalars(select(Space.id).where(Space.is_private.is_(True))))
    chats = [c for c in chats if (c.workspace_id or "default") not in sealed_spaces]
    turns = [t for t in turns if (t.workspace_id or "default") not in sealed_spaces]
    if not (chats or turns):
        return
    shut = private_now(session, _words_of(chats, turns))
    if not shut.refs:
        return
    for turn in turns:
        _hold_turn(session, turn, shut, key)
    for conversation in chats:
        _hold_replies(session, conversation, shut, key)
