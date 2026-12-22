"""What the notebook folder carries that hangs off no note: saved chats, and
reminders tied to neither a note nor a document. Written by
`export_folder.export`, read back by `export_folder.write`.

A locked private space is out of every read (`core/database`), so nothing
here has to leave it out.
"""

from __future__ import annotations

import json
import zipfile
from datetime import datetime

from sqlalchemy import select

from tessellate.core import paths
from tessellate.core.database import Conversation, Reminder, Space
from tessellate.entry.import_spaces import space_for
from tessellate.entry.rows import _json, _keep_updated, _parsed, _restore, _row

REMINDERS = "reminders.json"
CHATS = "chats/"

_LEFT_OUT = {"id", "workspace_id", "entry_id", "document_id", "forked_from_id"}
#: A turn's lists of note ids, and of ids of things the folder does not carry.
_NOTE_LISTS = ("note_ids", "board_ids", "connected_ids")
_NOT_CARRIED = ("file_ids", "media_file_ids", "image_media_ids")


def _record(row, spaces: dict) -> dict:  # noqa: ANN001
    return {"id": row.id, **_row(row, _LEFT_OUT), "space": spaces.get(row.workspace_id)}


def _transcript(title: str, messages: str) -> str:
    turns = "".join(f"\n**{t.get('question') or ''}**\n\n{t.get('answer') or ''}\n" for t in _turns(messages))
    return f"# {title}\n{turns}"


def _turns(messages: str) -> list[dict]:
    try:
        turns = json.loads(messages or "[]")
    except ValueError:
        return []
    return [t for t in turns if isinstance(t, dict)] if isinstance(turns, list) else []


def export(session, archive: zipfile.ZipFile, spaces: dict) -> dict:  # noqa: ANN001
    """Write them into `archive`; the manifest's counts."""
    loose = select(Reminder).where(Reminder.entry_id.is_(None), Reminder.document_id.is_(None)).order_by(Reminder.id)
    reminders = [_record(r, spaces) for r in session.scalars(loose)]
    archive.writestr(REMINDERS, json.dumps(reminders, ensure_ascii=False, indent=1))
    chats = 0
    for chat in session.scalars(select(Conversation).order_by(Conversation.id)):
        record = _record(chat, spaces)
        record["forked_from_id"] = chat.forked_from_id
        base = f"{CHATS}{chat.id}-{paths.slug(chat.title)}"
        archive.writestr(f"{base}.json", json.dumps(record, ensure_ascii=False, indent=1))
        archive.writestr(f"{base}.md", _transcript(chat.title, chat.messages))
        chats += 1
    return {"reminders": len(reminders), "chats": chats}


def place(rel: str, base: str, ext: str, data: bytes, groups: dict) -> bool:
    """File one member of the folder that is ours; False when it is not."""
    if rel == REMINDERS:
        groups["reminders"] = data
    elif not (rel.startswith(CHATS) and ext in (".md", ".json")):
        return False
    elif ext == ".json":  # the .md is the reading copy
        groups["chats"][base] = data
    return True


def read(reminders: bytes | None, chats: dict, skipped: list[str]) -> dict:
    """The records in the folder, for `ReadResult.extra`."""
    rows: list = []
    if reminders is not None:
        try:
            parsed = json.loads(reminders)
            rows = [r for r in parsed if isinstance(r, dict) and r.get("text")]
        except (ValueError, TypeError):
            skipped.append(f"{REMINDERS}: the reminders could not be read")
    found = []
    for base in sorted(chats):
        record = _json(chats[base])
        if record is None or not isinstance(record.get("messages"), str):
            skipped.append(f"{base}.json: the chat could not be read")
            continue
        found.append(record)
    return {"reminders": rows, "chats": found}


def _remapped(value: object, idmap: dict) -> object:
    """`value` with every note id in it replaced by the new one. A row naming a
    note that is not in the folder is dropped, so it cannot cite another note."""
    if isinstance(value, list):
        rows = [_remapped(item, idmap) for item in value]
        return [row for row in rows if row is not None]
    if not isinstance(value, dict):
        return value
    out = {key: _remapped(item, idmap) for key, item in value.items()}
    _remap_lists(out, idmap)
    if out.get("note_id") is None:
        return out
    if out["note_id"] not in idmap:
        return None
    out["note_id"] = idmap[out["note_id"]]
    return out


def _remap_lists(out: dict, idmap: dict) -> None:
    """The note rows and note id lists of one turn."""
    for key in ("raw_results", "sources"):
        if isinstance(out.get(key), list):
            out[key] = [dict(r, id=idmap[r["id"]]) for r in out[key] if isinstance(r, dict) and r.get("id") in idmap]
    for key in _NOTE_LISTS:
        if isinstance(out.get(key), list):
            out[key] = [idmap[i] for i in out[key] if i in idmap]


def _messages(messages: str, idmap: dict, docmap: dict) -> str:
    turns = []
    for turn in _turns(messages):
        turn = _remapped(turn, idmap)
        if turn is None:
            continue
        if isinstance(turn.get("document_ids"), list):
            turn["document_ids"] = [docmap[i] for i in turn["document_ids"] if i in docmap]
        for key in _NOT_CARRIED:
            if isinstance(turn.get(key), list):
                turn[key] = []
        turns.append(turn)
    return json.dumps(turns)


def _place_in(session, row, record: dict, made: dict, said: list[str]) -> bool:  # noqa: ANN001
    """The space the row came from. One from a private space goes into a
    private space or nowhere: it would be written readable anywhere else."""
    space = record.get("space")
    private = isinstance(space, dict) and bool(space.get("is_private"))
    opened = session.info.get("workspace_id")
    where = space_for(session, space, made) if private or opened in (None, "default", "all") else None
    if where is not None:
        row.workspace_id = where
    elif private:
        said.append("a chat or reminder from a private space: unlock the vault and import again")
    return where is not None or not private


def _day(moment: datetime | None) -> datetime | None:
    """The same instant however it was read: SQLite hands back no zone."""
    return moment.replace(tzinfo=None) if moment else None


def write(session, extra: dict, idmap: dict, docmap: dict, spaces: dict, said: list[str]) -> None:  # noqa: ANN001
    """Make the reminders and chats not already here."""
    have = {(r.text, _day(r.due_at)) for r in session.scalars(select(Reminder))}
    for record in extra.get("reminders") or []:
        due = _parsed("due_at", record.get("due_at"))
        if due is None or (record["text"], _day(due)) in have:
            continue
        row = Reminder(text=record["text"], due_at=due)
        _restore(row, record, _LEFT_OUT | {"space"})
        if _place_in(session, row, record, spaces, said):
            session.add(row)
    chats = {(_day(c.created_at), c.title): c for c in session.scalars(select(Conversation))}
    new_ids: dict = {}
    forks: list = []
    for record in extra.get("chats") or []:
        here = chats.get((_day(_parsed("created_at", record.get("created_at"))), record.get("title")))
        if here is not None:
            new_ids[record.get("id")] = here.id
            continue
        row = Conversation()
        _restore(row, record, _LEFT_OUT | {"space", "messages"})
        row.messages = _messages(record["messages"], idmap, docmap)
        if not _place_in(session, row, record, spaces, said):
            continue
        session.add(row)
        session.flush()
        new_ids[record.get("id")] = row.id
        if record.get("forked_from_id") is not None:
            forks.append((row, record))
    for row, record in forks:
        row.forked_from_id = new_ids.get(record["forked_from_id"])
        _keep_updated(row, record)


def space_names(session) -> dict:  # noqa: ANN001
    return {sp.id: {"name": sp.name, "icon": sp.icon, "is_private": bool(sp.is_private)}
            for sp in session.scalars(select(Space)) if sp.id != "default"}
