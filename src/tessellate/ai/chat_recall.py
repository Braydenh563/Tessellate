"""Past chats, recalled by their words and then by their meaning (L-chat-838).

One function for both doors: the agent's `search_chat_history` tool and the composer's "what did we say
about X" (`parity_reads._history`, which runs that tool). Words come first and cost no embedding. When
they find fewer chats than asked for, the recent chats' exchanges are read by meaning
(`board_meaning.by_meaning`: vectors cached by exact text, kept past the search's own similarity floor,
nothing when the embedding model is not ready). No stored index: a chat is a JSON column and a second
index would be a second thing to keep true.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.tools._common import PREVIEW_CHARS, _clip
from tessellate.core.database import LIKE_ESCAPE, Conversation, like_escape

#: Newest chats read by meaning, and the exchanges taken from each, newest chat first.
RECENT_CHATS = 40
EXCHANGES_PER_CHAT = 12


def _messages(conversation: Conversation) -> list[dict]:
    try:
        loaded = json.loads(conversation.messages)
    except (TypeError, ValueError):
        return []
    return [m for m in loaded if isinstance(m, dict)] if isinstance(loaded, list) else []


def _row(conversation: Conversation, messages: list[dict], excerpts: list[dict], by: str) -> dict:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "updated_at": conversation.updated_at.isoformat(),
        "turns": len(messages) // 2,
        "excerpts": excerpts,
        "by": by,
    }


def _excerpts(messages: list, term: str) -> list[dict]:
    """The matching turns of one chat, or its opening exchange when none match."""
    # The matching exchanges, not the whole thread: a long conversation
    # would spend the entire budget on one tool call. Whole turns, though
    #, a question that matched without the answer that followed it is
    # useless for "what did we decide?", which is the question this tool
    # exists to answer.
    wanted_indexes: set[int] = set()
    for index, message in enumerate(messages):
        content = str(message.get("content", ""))
        if not term or term.lower() in content.lower():
            turn_start = index - (index % 2)
            wanted_indexes.update({turn_start, turn_start + 1})
        if len(wanted_indexes) >= 6:
            break
    excerpts = [
        {
            "role": messages[i].get("role"),
            "text": _clip(str(messages[i].get("content", "")), PREVIEW_CHARS),
        }
        for i in sorted(wanted_indexes)
        if i < len(messages)
    ]
    return excerpts or [
        {"role": m.get("role"), "text": _clip(str(m.get("content", "")), PREVIEW_CHARS)} for m in messages[:2]
    ]


def _by_words(session: Session, term: str, limit: int) -> list[dict]:
    from tessellate.core.conversation_text import conversation_matches

    query = select(Conversation)
    if term:
        # Prefilter in SQL, then confirm in Python: `messages` is a JSON column, so a raw LIKE
        # also matches its keys ("tent" is inside "content").
        like = f"%{like_escape(term)}%"
        query = query.where(
            Conversation.title.ilike(like, escape=LIKE_ESCAPE) | Conversation.messages.ilike(like, escape=LIKE_ESCAPE)
        )
    rows = list(session.scalars(query.order_by(Conversation.updated_at.desc()).limit(limit * 4 if term else limit)))
    if term:
        rows = [c for c in rows if conversation_matches(c, term)][:limit]
    return [_row(c, m := _messages(c), _excerpts(m, term), "words") for c in rows]


def _by_meaning(session: Session, term: str, skip: set[int], room: int) -> list[dict]:
    from tessellate.ai import board_meaning
    from tessellate.core import deps

    chats = list(session.scalars(select(Conversation).order_by(Conversation.updated_at.desc()).limit(RECENT_CHATS)))
    pairs: list[tuple[tuple[int, int], str]] = []
    held: dict[int, tuple[Conversation, list[dict]]] = {}
    for chat in chats:
        if chat.id in skip:
            continue
        messages = _messages(chat)
        held[chat.id] = (chat, messages)
        for start in range(0, min(len(messages), EXCHANGES_PER_CHAT * 2) - 1, 2):
            text = " ".join(str(m.get("content", "")) for m in messages[start : start + 2]).strip()
            if text:
                pairs.append(((chat.id, start), text))
    #: The embedding budget per question (`board_meaning.EMBED_PER_QUERY`) is shorter than every exchange of every chat, so
    #: it must cut later exchanges of all the chats, never the older chats whole (L-chat-1461): opening exchanges first.
    pairs.sort(key=lambda pair: pair[0][1])
    out: list[dict] = []
    for chat_id, start in board_meaning.by_meaning(term, pairs, deps.get_embeddings()):
        if any(row["id"] == chat_id for row in out):
            continue
        chat, messages = held[chat_id]
        excerpts = [{"role": m.get("role"), "text": _clip(str(m.get("content", "")), PREVIEW_CHARS)} for m in messages[start : start + 2]]
        out.append(_row(chat, messages, excerpts, "meaning"))
        if len(out) >= room:
            break
    return out


def recall(session: Session, term: str, limit: int = 5) -> list[dict]:
    """The chats that mention `term`, then, up to `limit`, the ones that are about it; recent chats when `term` is empty."""
    found = _by_words(session, term, limit)
    if term and len(found) < limit:
        found += _by_meaning(session, term, {row["id"] for row in found}, limit - len(found))
    return found
