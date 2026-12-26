"""What else in the notebook mentions a question no note answered: documents, saved chats and reminders
(split out of `chat_said.py`, which is at its size line)."""

from __future__ import annotations

import json

from sqlalchemy import or_
from sqlalchemy.orm import Session

from tessellate.ai import note_rank
from tessellate.ai.tools.tool_write import reminder_texts
from tessellate.api.chat_cited import _RELATED_LIMIT
from tessellate.core.database import LIKE_ESCAPE, Conversation, like_escape
from tessellate.repo import chat_pool as chat_pool_repo
from tessellate.repo import documents as documents_repo
from tessellate.repo import reminders as reminder_repo


def _asks_only_this(chat: Conversation, question: str, words: list[str]) -> bool:
    """Whether a chat holds the words only as this very question: the chat it was just asked in, saved before the
    page has its id to send."""
    asked = question.strip().lower()
    try:
        turns = [str(turn.get("content") or "").strip().lower() for turn in json.loads(chat.messages or "[]")]
    except (ValueError, TypeError, AttributeError):
        return False
    rest = [text for text in turns if text != asked]
    title = (chat.title or "").lower().rstrip(".\u2026 ")
    if len(rest) == len(turns) or not asked.startswith(title):
        return False
    return not any(word in text for text in rest for word in words)


def _related_elsewhere(session: Session, question: str, chat_id: int | None = None) -> list[dict]:
    """Documents, saved chats and reminders matching a question no note answered; never `chat_id`, the one it is asked in."""
    #: The topic's words, not the sentence's: "about" and "the" are in every document, and the reply says each "mentions it".
    words = [term.lower() for term in note_rank.asked_about(question or "") if len(term) > 2][:6]
    if not words:
        return []
    found: list[dict] = []

    def _add(rows, kind: str, label_of, id_of, text_of=None) -> None:
        for row in rows:
            if len(found) >= _RELATED_LIMIT:
                return
            said = f"{label_of(row)} {text_of(row) if text_of else ''}".lower()
            word = next((w for w in words if w in said), words[0])
            #: Why it is here (L-chat-494): the word of the question it holds.
            found.append({"kind": kind, "id": id_of(row), "label": label_of(row), "reason": f"Mentions “{word}”"})

    # One query per kind, not one per (kind, word).
    #
    # This used to loop the six words and run three queries inside the loop,
    # so a question with six usable words cost eighteen round trips, each of
    # them an `ILIKE '%word%'` whose leading wildcard no index can serve: a
    # full scan of `documents.content` and `conversations.messages`, the two
    # widest text columns in the schema. Measured on a notebook of 2,000
    # documents, 2,000 saved chats and 2,000 reminders, 400 words of body
    # each: 139.8 ms median, on the path every chat answer takes when no note
    # answered the question. Folding the words into one OR per kind does the
    # same three scans once instead of six times.
    #
    # What changes: a document matching only the sixth word can now outrank
    # one matching the first, because the order is `updated_at` across the
    # whole match set rather than word by word. That is the better order for
    # this panel anyway (it says "related elsewhere", not "related to your
    # first noun"), and the kinds still fill in the same order, documents,
    # then chats, then reminders, so a question whose matches are all
    # documents still gets four documents.
    def _any_word(*columns):
        return or_(
            *(
                col.ilike(f"%{like_escape(word)}%", escape=LIKE_ESCAPE)
                for col in columns
                for word in words
            )
        )

    _add(
        documents_repo.mentioning_any(session, words, _RELATED_LIMIT),
        "document",
        lambda d: d.title or "Untitled",
        lambda d: d.id,
        lambda d: d.content or "",
    )
    _add(
        [
            chat
            for chat in chat_pool_repo.chats_matching(session, _any_word(Conversation.title, Conversation.messages), _RELATED_LIMIT + 1)
            if chat.id != chat_id and not _asks_only_this(chat, question, words)
        ],
        "chat",
        lambda c: c.title or "Untitled chat",
        lambda c: c.id,
        lambda c: c.messages if isinstance(c.messages, str) else "",
    )
    due = reminder_repo.matching(session, _any_word, 4 * _RELATED_LIMIT)
    words_of = reminder_texts(session, due)
    _add(
        #: One on a private note or document says nothing of its words, so it is not found by them either.
        [r for r in due if words_of[r.id] == (r.text or "")],
        "reminder",
        lambda r: r.text,
        lambda r: r.id,
    )
    # De-duplicated on (kind, id): one word matching a document's title and
    # another matching its body would otherwise list it twice.
    seen: set[tuple[str, int]] = set()
    unique: list[dict] = []
    for item in found:
        key = (item["kind"], item["id"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique[:_RELATED_LIMIT]
