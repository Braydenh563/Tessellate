"""No stored answer goes on quoting what is now private (SEC-14).

An Ask turn or a saved chat reply is redacted when it named a private note (its results, its marks, its attached
notes), repeats one of its sentences word for word, however it got there, or is a turn of a quiz or a run through
cards made from it. The question, the person's own words, stays; the answer, its thinking, its steps and its sources
go, and the reply says why. One pass does it for a note or a deck as it is shut away, and once for all that were
shut before this was so (`sweep`).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import crypto, first_line, vault
from tessellate.core.database import AskTurn, Conversation, Document, Space, Vault, impersonate_workspace
from tessellate.core.database_base import stamp
from tessellate.core.jsontext import json_list
from tessellate.repo import study as repo

#: What a stored answer says once what it quoted has been made private (audit 2026-10-05).
PRIVATE_ANSWER_REDACTED = (
    "This answer quoted a note that is now private, so its words were removed. "
    "Ask again to get an answer from what is still readable."
)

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


@dataclass
class Shut:
    """What is being shut away: the notes' ids, their word runs, and the questions a quiz can put from them."""

    ids: set[int] = field(default_factory=set)
    words: set[tuple[str, ...]] = field(default_factory=set)
    questions: set[str] = field(default_factory=set)
    #: Each word that says something, and each figure: what a chat's title may have been drawn from.
    single: set[str] = field(default_factory=set)

    def add_note(self, entry_id: int, text: str) -> None:
        self.ids.add(entry_id)
        self.words |= _word_runs(text)
        self.single |= _telling_words(text)
        from tessellate.ai import study

        self.questions.update(card.q for card in study.cards(text, facts=True))

    def add_set(self, text: str) -> None:
        """A saved quiz or deck: only its runs are its own, since its cards' words are its notes', which may be open.
        Its questions as they were put, blanks and all."""
        self.questions.update(_LISTED.findall(text))

    def quoted_in(self, text: str) -> bool:
        return bool(self.words) and not self.words.isdisjoint(_word_runs(text))


def of_note(entry_id: int, text: str) -> Shut:
    shut = Shut()
    shut.add_note(entry_id, text)
    return shut


def of_set(text: str) -> Shut:
    shut = Shut()
    shut.add_set(text)
    return shut


def redact(session: Session, shut: Shut) -> int:
    """Redact every answer that quotes it, in whichever space it is kept; how many. What a private space holds is
    sealed with the space, and its answers read its notes, so those stay."""
    redacted = 0
    with impersonate_workspace(session, ""):
        private = select(Space.id).where(Space.is_private.is_(True))
        if shut.ids or shut.words:
            for turn in session.scalars(select(AskTurn).where(AskTurn.workspace_id.not_in(private))):
                redacted += _redact_turn(turn, shut)
        for conversation in session.scalars(select(Conversation).where(Conversation.workspace_id.not_in(private))):
            redacted += _redact_conversation(conversation, shut)
    return redacted


def sweep(session: Session) -> int:
    """Once per notebook, the answers saved before their note or deck was followed into private (an older version left
    a quiz's later turns). The vault's row says it is done, so a restored backup is looked through again. The caller
    holds the key and commits."""
    row, key = session.scalar(select(Vault).limit(1)), vault.key()
    if row is None or key is None or row.answers_checked_at is not None:
        return 0
    redacted, notes = 0, repo.private_texts(session)
    for at in range(0, len(notes), _AT_ONCE):
        shut = Shut()
        for entry_id, content in notes[at : at + _AT_ONCE]:
            shut.add_note(entry_id, _opened(key, content))
        redacted += redact(session, shut)
    decks = Shut()
    with impersonate_workspace(session, ""):
        for document in session.scalars(select(Document).where(Document.is_private.is_(True))):
            if repo.record_of(_opened(key, document.properties)):
                decks.add_set(_opened(key, document.content))
    if decks.questions:
        redacted += redact(session, decks)
    row.answers_checked_at = stamp()
    return redacted


def _opened(key: bytes, value: str | None) -> str:
    """The words, or none when they were sealed under a key a password reset removed."""
    if not crypto.is_encrypted(value or ""):
        return value or ""
    try:
        return crypto.decrypt(key, value)
    except crypto.DecryptionError:
        return ""


def _word_runs(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"\w+", (text or "").lower())
    return {tuple(words[i : i + _QUOTE_WORDS]) for i in range(len(words) - _QUOTE_WORDS + 1)}


def _telling_words(text: str) -> set[str]:
    from tessellate.ai import general_ask

    return general_ask.subject_stems(text or "")


def _ids_in(value) -> set[int]:  # noqa: ANN001
    """Every note id a stored answer's bookkeeping names: plain ids, and the
    `id` / `note_id` of each dict (raw results, grounding marks)."""
    found: set[int] = set()
    for item in value or []:
        if isinstance(item, int) and not isinstance(item, bool):
            found.add(item)
        elif isinstance(item, dict):
            for key in ("id", "note_id", "entry_id"):
                if isinstance(item.get(key), int):
                    found.add(item[key])
    return found


def _redact_turn(turn: AskTurn, shut: Shut) -> int:
    """1 when this Ask turn was redacted, else 0."""
    if turn.answer == PRIVATE_ANSWER_REDACTED:
        return 0
    results, connected = json_list(turn.raw_result_ids), json_list(turn.connected_ids)
    named = shut.ids & (_ids_in(results) | _ids_in(connected) | _ids_in(json_list(turn.grounding)))
    if not named and not shut.quoted_in(" ".join((turn.answer or "", turn.grounding or "", turn.match_info or ""))):
        return 0
    turn.answer = PRIVATE_ANSWER_REDACTED
    turn.grounding = "[]"
    turn.match_info = "{}"
    turn.raw_result_ids = json.dumps([i for i in results if i not in shut.ids])
    turn.connected_ids = json.dumps([i for i in connected if i not in shut.ids])
    return 1


def _names_or_quotes(reply: dict, shut: Shut) -> bool:
    """Whether an assistant reply lists the note among its sources or holds its words."""
    ids = _ids_in(reply.get("raw_results")) | _ids_in(reply.get("connected_ids")) | _ids_in(reply.get("sentence_grounding"))
    return bool(shut.ids & ids) or shut.quoted_in(json.dumps(reply, ensure_ascii=False))


def _with_their_runs(replies: list[tuple], shut: Shut) -> list[dict]:
    """The note's own replies, and every reply of a run one of them, or one of its set's questions, is in."""
    tied: set[str] = set()
    for message, named, runs in replies:
        if runs and (named or any(q in str(message.get("content")) for q in shut.questions)):
            tied |= runs
    return [message for message, named, runs in replies if named or runs & tied]


def _quoting_replies(messages: list, shut: Shut) -> list[dict]:
    """The assistant replies that name or quote the note, and every turn of a quiz or a run through cards that does:
    its later turns name no note, and "The answer was: Paris" is too short to be found as a quote."""
    replies, asked_with_it = [], False  # (the reply, whether it is the note's, the runs it is a turn of)
    for message in (m for m in messages if isinstance(m, dict)):
        if message.get("role") == "user":
            asked_with_it = bool(shut.ids & _ids_in(message.get("note_ids")))
        elif message.get("role") == "assistant" and not message.get("redacted"):
            runs = {(quiz or finished).casefold() for quiz, finished in _RUN.findall(str(message.get("content") or ""))}
            listed = not shut.questions.isdisjoint(_LISTED.findall(str(message.get("content") or "")))
            replies.append((message, asked_with_it or listed or _names_or_quotes(message, shut), runs))
    return _with_their_runs(replies, shut)


def _redact_conversation(conversation: Conversation, shut: Shut) -> int:
    """How many assistant replies in this conversation were redacted."""
    messages = json_list(conversation.messages)
    quoting = _quoting_replies(messages, shut)
    for message in quoting:
        keep = {k: message[k] for k in ("role", "persona", "elapsed_ms", "tokens") if k in message}
        message.clear()
        message.update(keep, content=PRIVATE_ANSWER_REDACTED, redacted=True)
    if quoting:
        conversation.messages = json.dumps(messages)
        _retitle(conversation, messages, shut)
    return len(quoting)


def _retitle(conversation: Conversation, messages: list, shut: Shut) -> None:
    """A chat is named by the model from its first answer ("PIN 4417"): one with a word of the note that the person did
    not type goes back to their question."""
    typed = [str(m.get("content") or "") for m in messages if isinstance(m, dict) and m.get("role") == "user"]
    if _telling_words(conversation.title) & shut.single - _telling_words(" ".join(typed)):
        conversation.title = first_line.question_title(typed[0] if typed else "") or "Private chat"
