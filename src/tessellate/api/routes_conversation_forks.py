"""Forking a chat, and the tree its forks make (L-chat-1654).

Out of routes_conversations.py (its size ratchet): the copy a fork makes, and
the walk that answers which chat came from which.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import bounds
from tessellate.api.routes_conversations import _existing, _summary
from tessellate.core.database import Conversation
from tessellate.core.deps import get_session
from tessellate.entry import private_answers
from tessellate.entry.manager import log_action
from tessellate.repo import conversations as conversations_repo

router = APIRouter(prefix="/conversations", tags=["conversations"])


class ForkBody(BaseModel):
    """Where to cut the copy. Omitted means the whole conversation."""

    #: The turn to keep *up to and including*. Same indexing `truncate` uses: 
    #: one turn is a user message and its answer, so the message slice is
    #: `(up_to + 1) * 2`. `None` means "all of it", which is the plain
    #: duplicate case.
    up_to: int | None = Field(default=None, le=bounds.HISTORY_MAX_TURNS * 100)
    title: str | None = Field(default=None, max_length=120)
    #: Words after the chat's own title, "Planning (before the edit)" (audit 1028
    #: E48): the chat client holds no title, so it cannot build one. A `title` wins.
    suffix: str | None = Field(default=None, max_length=40)


@router.post("/{conversation_id}/fork", status_code=201)
def fork_conversation(
    conversation_id: int, body: ForkBody, session: Session = Depends(get_session)
) -> dict:
    """Copy a conversation, optionally only as far as one turn.

    Asked for directly: *"ability to fork conversations"*. The need is the one
    every chat interface eventually grows: a thread reaches a good state and
    you want to try a different direction **without losing the one you have**.
    Today the only way is to keep asking and then delete what you did not
    want, which is destructive and cannot be undone.

    A copy rather than a branch pointer, deliberately. Conversations here are
    one JSON blob per row (see `Conversation`'s own docstring on why that is
    the right size for a single-user app), and a real branch would mean
    turning that into a tree with shared ancestry, a merge story and a
    migration: an enormous amount of machinery so that two threads can share
    the bytes of the first three messages. Copying is O(one chat) of disk and
    behaves exactly as a reader expects: the fork is a normal conversation
    from the moment it exists, and editing it cannot reach back into its
    parent.
    """
    conversation = _existing(session, conversation_id)
    messages = json.loads(conversation.messages)
    if body.up_to is not None:
        if body.up_to >= (len(messages) + 1) // 2:
            #: Past the last turn is not a place to cut (audit AI18: 999 forked
            #: the whole chat and answered 201): the one error shape names it.
            raise RequestValidationError([{"loc": ("body", "up_to"), "msg": "That turn is past the end of this chat.", "type": "value_error"}])
        #: `max(0, …)` rather than refusing a negative: a fork with nothing in
        #: it is a new chat, which is a reasonable thing to have asked for and
        #: a silly thing to return an error about.
        messages = messages[: max(0, (body.up_to + 1) * 2)]
    #: The name says where it came from, because a Library listing two
    #: identically-named chats is the thing that makes forking unusable.
    named, suffix = (body.title or "").strip(), (body.suffix or "").strip() or "fork"
    if named or not conversation.sealed_title:
        title, sealed_title = (named or f"{conversation.title} ({suffix})")[:120], ""
    else:
        title, sealed_title = private_answers.copied_title(conversation, suffix)
    fork = Conversation(
        title=title,
        sealed_title=sealed_title,
        messages=json.dumps(messages),
        workspace_id=conversation.workspace_id,
        #: The parent and the last turn kept, for the fork mark and the tree (L-chat-1654);
        #: None for a copy cut before the first turn, which kept no turn at all.
        forked_from_id=conversation.id,
        forked_at_turn=(len(messages) + 1) // 2 - 1 if messages else None,
    )
    conversations_repo.add(session, fork)
    session.commit()
    log_action(session, "created", "conversation", fork.id)
    return _summary(fork)


#: A tree deeper or wider than this is not one a person forked by hand; the walk stops there.
FORK_TREE_CAP = 500


@router.get("/{conversation_id}/forks")
def fork_tree(conversation_id: int, session: Session = Depends(get_session)) -> dict:
    """The tree of forks this chat sits in, from the oldest chat still here (L-chat-1654).

    The owner asked for the fork icon and a tree of the forks. Up through
    `forked_from_id` to the first chat whose parent is gone or was never
    set, then down one level per query. A parent that was deleted leaves
    its forks a tree of their own (`parent_gone`); its Undo rejoins them.
    Both walks keep a seen set, so a cycle (no route makes one) cannot loop.
    """
    current = _existing(session, conversation_id)
    root, seen, parent_gone = current, {current.id}, False
    while root.forked_from_id is not None and root.forked_from_id not in seen:
        parent = conversations_repo.get(session, root.forked_from_id)
        if parent is None:
            parent_gone = True
            break
        seen.add(parent.id)
        root = parent

    def node(conversation: Conversation) -> dict:
        return {
            "id": conversation.id,
            "title": private_answers.title_of(conversation),
            "turns": len(json.loads(conversation.messages)) // 2,
            "forked_at_turn": conversation.forked_at_turn,
            "archived": conversation.archived_at is not None,
            "updated_at": conversation.updated_at.isoformat(),
            "children": [],
        }

    top = {**node(root), "parent_gone": parent_gone}
    nodes, frontier, placed = {root.id: top}, [root.id], {root.id}
    while frontier and len(placed) < FORK_TREE_CAP:
        level = []
        for child in conversations_repo.forked_from(session, frontier):
            if child.id in placed or len(placed) >= FORK_TREE_CAP:
                continue
            placed.add(child.id)
            nodes[child.id] = node(child)
            nodes[child.forked_from_id]["children"].append(nodes[child.id])
            level.append(child.id)
        frontier = level
    return {"root": top, "current": current.id}
