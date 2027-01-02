"""What else in the notebook mentions a question no note answered: documents, saved chats and reminders
(split out of `chat_said.py`, which is at its size line)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from functools import partial
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from tessellate.ai import clock_words, note_rank, realise
from tessellate.ai.reminder_private import reminder_texts
from tessellate.api import chat_cited, chat_related
from tessellate.api.chat_related import MOST
from tessellate.core import deps
from tessellate.core.calendar_words import day_said
from tessellate.core.config import user_now
from tessellate.core.database import LIKE_ESCAPE, Conversation, like_escape
from tessellate.entry import link_worth
from tessellate.repo import chat_pool as chat_pool_repo
from tessellate.repo import documents as documents_repo
from tessellate.repo import reminders as reminder_repo

#: The newest of each kind that are read; the best three of them are shown.
_READ = 20


def _asks_only_this(chat: Conversation, question: str, words: list[str]) -> bool:
    """Whether a chat holds the words only as this very question: the chat it was just asked in, saved before the
    page has its id to send."""
    asked = question.strip().lower()
    turns = [text.strip().lower() for text in _turns(chat)]
    rest = [text for text in turns if text != asked]
    title = (chat.title or "").lower().rstrip(".\u2026 ")
    if len(rest) == len(turns) or not asked.startswith(title):
        return False
    return not any(word in text for text in rest for word in words)


def _related_elsewhere(session: Session, question: str, chat_id: int | None = None) -> list[dict]:
    """The documents, saved chats and reminders worth a look for a question no note answered, best first, three at most;
    never `chat_id`, the one it is asked in. Each says why in its own words (L-chat-8506): the sentence that holds what
    was asked, or for a reminder when it is due. One that holds under half of the asked words is not about it."""
    words = _asked_words(question)
    if not words:
        return []

    found: list[tuple[int, dict]] = []
    for kind, ref, label, text, reason in [
        *_documents(session, words), *_chats(session, words, question, chat_id), *_reminders(session, words),
    ]:
        holds = len(link_worth.held(f"{label} {text}", words))
        if holds * 2 >= len(words):
            found.append((-holds, {"kind": kind, "id": ref, "label": label, "reason": reason}))
    return [item for _, item in sorted(found, key=lambda pair: pair[0])[:MOST]]


def shown_again(session: Session, messages: list[dict], chat_id: int) -> None:
    """Put the rows a saved answer showed back on it, read again now: a turn keeps only which things they were, so one
    since binned, made private or unlinked is not named by an old chat (L-chat-8506)."""
    asked = ""
    for message in messages:
        if message.get("role") == "user":
            asked = message.get("content") or ""
        if were := {(row.get("kind"), row.get("id")) for row in message.pop("related", None) or []}:
            message["related"] = _again(session, message, asked, were, chat_id)


def _again(session: Session, message: dict, asked: str, were: set[tuple], chat_id: int) -> list[dict]:
    notes = {ref for kind, ref in were if kind == "note"}
    if not notes:
        return [row for row in _related_elsewhere(session, asked, chat_id) if (row["kind"], row["id"]) in were]
    cited = {nid for kind, nid in chat_cited._cited_ids({"grounding": message.get("sentence_grounding")}) if kind == "entry"}
    return chat_related.items(session, cited, chat_cited.note_name, asked, only=notes) if cited else []


#: What each kind brings: (kind, id, what it is called, its text, why it is worth opening).
_Found = Iterator[tuple[str, int, str, str, str]]


def _any_word(words: list[str], *columns: Any) -> Any:
    """One OR per kind, not one query per (kind, word): a leading wildcard is a full scan of the two widest text columns
    in the schema, and six words cost eighteen of them (139.8 ms on 2,000 items of each kind)."""
    return or_(*(col.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE) for col in columns for word in words))


def _documents(session: Session, words: list[str]) -> _Found:
    for doc in documents_repo.mentioning_any(session, words, _READ):
        title, text = doc.title or "Untitled", doc.content or ""
        yield "document", doc.id, title, text, _quoted(text, words, title)


def _chats(session: Session, words: list[str], question: str, chat_id: int | None) -> _Found:
    clause = _any_word(words, Conversation.title, Conversation.messages)
    for chat in chat_pool_repo.chats_matching(session, clause, _READ):
        if chat.id == chat_id or _asks_only_this(chat, question, words):
            continue
        title = chat.title or "Untitled chat"
        text = "\n".join(turn for turn in _turns(chat) if turn.strip().lower() != question.strip().lower())
        yield "chat", chat.id, title, text, _quoted(text, words, title)


def _reminders(session: Session, words: list[str]) -> _Found:
    due = reminder_repo.matching(session, partial(_any_word, words), _READ)
    said = reminder_texts(session, due)
    for row in due:
        #: One on a private note or document says nothing of its words, so it is not found by them either.
        if said[row.id] == (row.text or ""):
            yield "reminder", row.id, row.text, "", _when(row.due_at, row.done)


def _asked_words(question: str) -> list[str]:
    """The topic's words, not the sentence's: "about" and "the" are in every document, and "plan" in half of them."""
    terms = " ".join(term for term in note_rank.asked_about(question or "") if len(term) > 2)
    return sorted(link_worth.own_words(terms), key=terms.lower().find)[:6]


def _turns(chat: Conversation) -> list[str]:
    try:
        return [str(turn.get("content") or "") for turn in json.loads(chat.messages or "[]")]
    except (ValueError, TypeError, AttributeError):
        return []


def _quoted(text: str, words: list[str], title: str) -> str:
    """The sentence that holds what was asked; "" when only the title does, which says so itself."""
    line = link_worth.line_holding(text, words, title)
    return f"“{line}”" if line else ""


def _when(due_at: datetime, done: bool) -> str:
    due = f"{realise.localised_days(day_said(due_at, user_now(deps.get_config())))} at {clock_words.clock_time(due_at)}"
    return f"Done, was due {due}" if done else f"Due {due}"
