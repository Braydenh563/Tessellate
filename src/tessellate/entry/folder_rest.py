"""What the notebook folder carries that hangs off no note: saved chats, reminders
tied to neither a note nor a document, and the Library's files and links (`folder_files`). Written by
`export_folder.export`, read back by `export_folder.write`.

A locked private space is out of every read (`core/database`), so nothing
here has to leave it out.
"""

from __future__ import annotations

import json
import zipfile

from sqlalchemy import select

from tessellate.core import paths
from tessellate.core.database import Conversation, Reminder, Space
from tessellate.entry import folder_files
from tessellate.entry.bin import including_binned
from tessellate.entry.import_spaces import place_in
from tessellate.entry.rows import _json, _keep_updated, _parsed, _restore, _row, back_from_bin, day_of, live_first

REMINDERS = "reminders.json"
CHATS = "chats/"

_LEFT_OUT = {"id", "workspace_id", "entry_id", "document_id", "forked_from_id"}
#: A turn's lists of note ids, and of ids of things the folder does not carry.
_NOTE_LISTS = ("note_ids", "board_ids", "connected_ids")
_NOT_CARRIED = ("file_ids", "media_file_ids", "image_media_ids", "thing_refs")


def record(row, spaces: dict) -> dict:  # noqa: ANN001
    return {"id": row.id, **_row(row, _LEFT_OUT), "space": spaces.get(row.workspace_id)}


def transcript(title: str, messages: str) -> str:
    turns = "".join(f"\n**{t.get('question') or ''}**\n\n{t.get('answer') or ''}\n" for t in dict_list(messages))
    return f"# {title}\n{turns}"


def dict_list(stored: str | None) -> list[dict]:
    """A stored JSON column's objects; anything else in it, or bad JSON, is left out."""
    try:
        rows = json.loads(stored or "[]")
    except ValueError:
        return []
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def export(session, archive: zipfile.ZipFile, spaces: dict, kept, missing: list[str], media_names: dict[str, str]) -> dict:  # noqa: ANN001, PLR0913
    """Write them into `archive`; the manifest's counts. `kept` is what the Library holds (`folder_files.kept`)."""
    loose = select(Reminder).where(Reminder.entry_id.is_(None), Reminder.document_id.is_(None)).order_by(Reminder.id)
    reminders = [record(r, spaces) for r in session.scalars(loose)]
    archive.writestr(REMINDERS, json.dumps(reminders, ensure_ascii=False, indent=1))
    chats = 0
    for chat in session.scalars(select(Conversation).order_by(Conversation.id)):
        kept_chat = {**record(chat, spaces), "forked_from_id": chat.forked_from_id}
        base = f"{CHATS}{chat.id}-{paths.slug(chat.title)}"
        archive.writestr(f"{base}.json", json.dumps(kept_chat, ensure_ascii=False, indent=1))
        archive.writestr(f"{base}.md", transcript(chat.title, chat.messages))
        chats += 1
    return {"reminders": len(reminders), "chats": chats, **folder_files.export(session, archive, spaces, kept, missing, media_names)}


def place(rel: str, base: str, ext: str, data: bytes, groups: dict) -> bool:
    """File one member of the folder that is ours; False when it is not."""
    if folder_files.place(rel, data, groups):
        return True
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
    for turn in dict_list(messages):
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


def write(session, extra: dict, idmap: dict, docmap: dict, spaces: dict, said: list[str]) -> None:  # noqa: ANN001
    """Make the reminders and chats not already here."""
    with including_binned(session):
        have = live_first(session.scalars(select(Reminder)), lambda r: (r.text, day_of(r.due_at)))
    for record in extra.get("reminders") or []:
        due = _parsed("due_at", record.get("due_at"))
        if due is None:
            continue
        if (here := have.get((record["text"], day_of(due)))) is not None:
            back_from_bin(session, "reminder", here, record)
            continue
        row = Reminder(text=record["text"], due_at=due)
        _restore(row, record, _LEFT_OUT | {"space"})
        if place_in(session, row, record, spaces, said):
            session.add(row)
    #: Held titles all read alike, so what is sealed tells their chats apart.
    chats = {(day_of(c.created_at), c.title, c.sealed_title): c for c in session.scalars(select(Conversation))}
    new_ids: dict = {}
    forks: list = []
    for record in extra.get("chats") or []:
        day = day_of(_parsed("created_at", record.get("created_at")))
        here = chats.get((day, record.get("title"), record.get("sealed_title") or ""))
        if here is not None:
            new_ids[record.get("id")] = here.id
            continue
        row = Conversation()
        _restore(row, record, _LEFT_OUT | {"space", "messages"})
        row.messages = _messages(record["messages"], idmap, docmap)
        if not place_in(session, row, record, spaces, said):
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
