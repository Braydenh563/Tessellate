"""The chat sidebar's folders (L-chat-300): list, make (optionally holding chats), rename, delete.

A folder is a name on each chat (`Conversation.folder`) plus a kept list for empty ones
(`core/chat_folders.py`). Filing and renaming are organising, not using, so `updated_at` stays
(`conversations_repo.set_quietly`). Deleting with the chats hands back each chat's whole row,
the way a single chat's delete does, so Undo can send them back."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.api.routes_conversations import _restore_row
from tessellate.core import chat_folders, deps
from tessellate.core.database import Conversation
from tessellate.core.deps import get_session
from tessellate.entry.manager import log_action
from tessellate.repo import conversations as conversations_repo

router = APIRouter(prefix="/chat-folders", tags=["conversations"])


class MakeBody(BaseModel):
    name: str = Field(default="New folder", max_length=200)
    #: Chats to file in it at once (a drag of one chat onto another).
    chat_ids: list[int] = Field(default_factory=list, max_length=500)
    #: True numbers the name when it is taken ("New folder 2"); false files into the folder that has it.
    unique: bool = False


class RenameBody(BaseModel):
    name: str = Field(max_length=200)
    to: str = Field(max_length=200)


class DeleteBody(BaseModel):
    name: str = Field(max_length=200)
    #: "keep": the chats leave the folder; "delete": the chats go with it.
    chats: Literal["keep", "delete"] = "keep"


def _chats_in(session: Session, name: str) -> list[Conversation]:
    return list(session.scalars(select(Conversation).where(Conversation.folder == name).order_by(Conversation.id)))


def _used(session: Session) -> dict[str, int]:
    counts: dict[str, int] = {}
    for (folder,) in session.execute(select(Conversation.folder).where(conversations_repo.LIVE, Conversation.folder != "")):
        if folder:
            counts[folder] = counts.get(folder, 0) + 1
    return counts


def _listing(session: Session) -> list[dict]:
    counts = _used(session)
    return [{"name": n, "count": counts.get(n, 0)} for n in chat_folders.known(deps.get_config(), set(counts))]


@router.get("")
def list_folders(session: Session = Depends(get_session)) -> dict:
    return {"folders": _listing(session)}


@router.post("", status_code=201)
def make_folder(body: MakeBody, session: Session = Depends(get_session)) -> dict:
    config = deps.get_config()
    name = chat_folders.clean_name(body.name) or "New folder"
    existing = [f["name"] for f in _listing(session)]
    same = next((e for e in existing if e.casefold() == name.casefold()), None)
    if body.unique:
        name = chat_folders.unused_name(set(existing), name)
    elif same:
        name = same
    for chat_id in body.chat_ids:
        chat = session.get(Conversation, chat_id)
        if chat is not None:
            conversations_repo.set_quietly(session, chat, folder=name)
    chat_folders.save(config, [*chat_folders.kept(config), name])
    session.commit()
    return {"name": name, "folders": _listing(session)}


@router.post("/rename")
def rename_folder(body: RenameBody, session: Session = Depends(get_session)) -> dict:
    config = deps.get_config()
    old, new = body.name, chat_folders.clean_name(body.to)
    if not new:
        raise HTTPException(status_code=422, detail="A folder needs a name.")
    known = [f["name"] for f in _listing(session)]
    if old not in known:
        raise HTTPException(status_code=404, detail="That folder is not here.")
    if new != old and any(k.casefold() == new.casefold() and k != old for k in known):
        raise HTTPException(status_code=409, detail=f"There is already a folder called “{new}”.")
    for chat in _chats_in(session, old):
        conversations_repo.set_quietly(session, chat, folder=new)
    chat_folders.save(config, [n for n in chat_folders.kept(config) if n != old] + [new])
    session.commit()
    return {"name": new, "folders": _listing(session)}


@router.post("/delete")
def delete_folder(body: DeleteBody, session: Session = Depends(get_session)) -> dict:
    """The folder goes; its chats leave it (`keep`) or go with it (`delete`; archived ones are kept and leave)."""
    config = deps.get_config()
    name = body.name
    if name not in [f["name"] for f in _listing(session)]:
        raise HTTPException(status_code=404, detail="That folder is not here.")
    moved: list[int] = []
    restore: list[dict] = []
    for chat in _chats_in(session, name):
        if body.chats == "delete" and chat.archived_at is None:
            restore.append(_restore_row(chat))
            log_action(session, "deleted", "conversation", chat.id)
            conversations_repo.delete(session, chat)
        else:
            moved.append(chat.id)
            conversations_repo.set_quietly(session, chat, folder="")
    chat_folders.save(config, [n for n in chat_folders.kept(config) if n != name])
    session.commit()
    return {"name": name, "moved": moved, "restore": restore, "folders": _listing(session)}
