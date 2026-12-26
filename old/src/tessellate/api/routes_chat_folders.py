"""The chat sidebar's folders (L-chat-300): list, make (optionally holding chats), rename, delete.

A folder is a name on each chat (`Conversation.folder`) plus a kept list for empty ones
(`core/chat_folders.py`). Filing and renaming are organising, not using, so `updated_at` stays
(`conversations_repo.set_quietly`). Deleting with the chats hands back each chat's whole row,
the way a single chat's delete does, so Undo can send them back."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tessellate.api import paging
from tessellate.api.routes_conversations import _restore_row
from tessellate.core import chat_folders, deps
from tessellate.core.database import Conversation
from tessellate.core.deps import get_session
from tessellate.entry import private_space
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


def _listing(session: Session) -> list[dict]:
    counts = conversations_repo.folder_counts(session)
    names = chat_folders.known(deps.get_config(), set(counts), _open_here(session))
    return [{"name": n, "count": counts.get(n, 0)} for n in names]


def _open_here(session: Session) -> list[str]:
    """The space the request is in, if it has folder names of its own and is open. All spaces lists none, as it lists no private chat."""
    here = session.info.get("workspace_id")
    shut = here in (session.info.get("sealed_workspaces") or ())
    return [here] if here in chat_folders.private_spaces(deps.get_config()) and not shut else []


def _keep(session: Session, name: str, chats: list[Conversation], drop: str | None = None) -> None:
    """Keep `name` where it belongs, in place of `drop`: with a private space when only its chats are filed
    there (none yet: when the request is in it), else in the plain list every space reads."""
    config = deps.get_config()
    private = set(private_space.private_space_ids(session))
    homes = {c.workspace_id for c in chats} or {session.info.get("workspace_id")}
    home = next(iter(homes)) if len(homes) == 1 and homes <= private and name not in chat_folders.kept(config) else None
    if drop is not None:
        _forget(session, drop)
    if home is None:
        chat_folders.save(config, [*chat_folders.kept(config), name])
    else:
        chat_folders.private_save(config, home, [*chat_folders.private_kept(config, home), name])


def _forget(session: Session, name: str) -> None:
    config = deps.get_config()
    chat_folders.save(config, [n for n in chat_folders.kept(config) if n != name])
    for space in _open_here(session):
        chat_folders.private_save(config, space, [n for n in chat_folders.private_kept(config, space) if n != name])


@router.get("")
def list_folders(
    response: Response,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    cursor: str | None = paging.cursor_param(),
    session: Session = Depends(get_session),
) -> dict:
    """A page of folders (`X-Total-Count` is all of them); the sidebar pages until it has them."""
    start = paging.start(cursor, offset)
    folders = _listing(session)
    response.headers["X-Total-Count"] = str(len(folders))
    paging.finish(response, start, limit, len(folders))
    return {"folders": folders[start : start + limit]}


@router.post("", status_code=201)
def make_folder(body: MakeBody, session: Session = Depends(get_session)) -> dict:
    name = chat_folders.clean_name(body.name) or "New folder"
    existing = [f["name"] for f in _listing(session)]
    same = next((e for e in existing if e.casefold() == name.casefold()), None)
    if body.unique:
        name = chat_folders.unused_name(set(existing), name)
    elif same:
        name = same
    chats = [chat for chat_id in body.chat_ids if (chat := conversations_repo.get(session, chat_id)) is not None]
    for chat in chats:
        conversations_repo.set_quietly(session, chat, folder=name)
    _keep(session, name, chats)
    session.commit()
    return {"name": name, "folders": _listing(session)}


@router.post("/rename")
def rename_folder(body: RenameBody, session: Session = Depends(get_session)) -> dict:
    old, new = body.name, chat_folders.clean_name(body.to)
    if not new:
        raise HTTPException(status_code=422, detail="A folder needs a name.")
    known = [f["name"] for f in _listing(session)]
    if old not in known:
        raise HTTPException(status_code=404, detail="That folder is not here.")
    if new != old and any(k.casefold() == new.casefold() and k != old for k in known):
        raise HTTPException(status_code=409, detail=f"There is already a folder called “{new}”.")
    chats = conversations_repo.in_folder(session, old)
    for chat in chats:
        conversations_repo.set_quietly(session, chat, folder=new)
    _keep(session, new, chats, drop=old)
    session.commit()
    return {"name": new, "folders": _listing(session)}


@router.post("/delete")
def delete_folder(body: DeleteBody, session: Session = Depends(get_session)) -> dict:
    """The folder goes; its chats leave it (`keep`) or go with it (`delete`; archived ones are kept and leave)."""
    name = body.name
    if name not in [f["name"] for f in _listing(session)]:
        raise HTTPException(status_code=404, detail="That folder is not here.")
    moved: list[int] = []
    restore: list[dict] = []
    for chat in conversations_repo.in_folder(session, name):
        if body.chats == "delete" and chat.archived_at is None:
            restore.append(_restore_row(chat))
            log_action(session, "deleted", "conversation", chat.id)
            conversations_repo.delete(session, chat)
        else:
            moved.append(chat.id)
            conversations_repo.set_quietly(session, chat, folder="")
    _forget(session, name)
    session.commit()
    return {"name": name, "moved": moved, "restore": restore, "folders": _listing(session)}
