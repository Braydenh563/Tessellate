"""Saved chats as `sync_rows` carries them (L-general-3191): the title, the folder, pinned, archived, and every turn.

A turn names notes, files, boards and other chats by this computer's numbers, in its lists, its frame and the links in
its text: each goes by its sid and lands with the other computer's own number. What is private, or is not there, is left
out. What a turn offers to do or to carry on with (`acts`, `resume`) belongs to the computer it was said on."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any

from sqlalchemy.orm import Session

from tessellate.core import clock
from tessellate.core.database import Conversation
from tessellate.entry import sync_named
from tessellate.entry.sync_facts import iso, when
from tessellate.entry.sync_rows import Kind
from tessellate.repo import conversations

_LISTS = {"note_ids": "note", "board_ids": "board", "connected_ids": "note", "document_ids": "document", "file_ids": "file",
          "image_media_ids": "media", "media_file_ids": "media"}
#: Lists of rows, the key that names the note, and nothing else in them does.
_ROWS = {"raw_results": "id", "sources": "id", "sentence_grounding": "note_id"}
_REFS = {"note": "note", "document": "document", "board": "board", "file": "file", "media": "media", "chat": "conversation"}
_STAYS = ("acts", "resume")
_LINKS = {"#/notes/": "note", "#/docs/": "document", "#/library/file/": "file", "#/library/board/": "board"}
_LINK = re.compile("(" + "|".join(map(re.escape, _LINKS)) + r")([0-9A-Za-z_-]+:[0-9A-Za-z_:-]+|\d+)")
Turn = Callable[[str, Any], Any]


def _carried(value: Any, turn: Turn, text: Callable[[str], str]) -> Any:
    """A turn with every number turned by `turn(kind, number)`, None being left out, and its words by `text`."""
    if isinstance(value, str):
        return text(value)
    if isinstance(value, list):
        return [_carried(x, turn, text) for x in value]
    if not isinstance(value, dict):
        return value
    return {key: _named(key, held, turn, text) if isinstance(held, list) else _carried(held, turn, text)
            for key, held in value.items() if key not in _STAYS}


def _named(key: str, held: list, turn: Turn, text: Callable[[str], str]) -> list:
    """A list under `key`: of numbers, of rows with one, or of anything else."""
    if key in _LISTS:
        return [x for x in (turn(_LISTS[key], i) for i in held) if x is not None]
    if key in _ROWS:
        on = _ROWS[key]
        return _still_there(on, ({**_carried(r, turn, text), on: turn("note", r[on])} for r in held if isinstance(r, dict) and on in r))
    if key == "refs":
        return _refs(held, turn)
    return [_carried(x, turn, text) for x in held]


def _refs(held: list, turn: Turn) -> list[dict]:
    named = (r for r in held if isinstance(r, dict) and r.get("kind") in _REFS)
    return _still_there("id", ({**r, "id": turn(_REFS[r["kind"]], r.get("id"))} for r in named))


def _still_there(on: str, rows: Iterable[dict]) -> list[dict]:
    return [r for r in rows if r[on] is not None]


def _turns(value: object) -> list[dict]:
    if not isinstance(value, list) or not all(isinstance(m, dict) and m.get("role") in ("user", "assistant") for m in value):
        raise ValueError("a chat is a list of turns")
    return value


def _words(messages: list) -> set[tuple[str, str, str]]:
    """What each turn says, a held one by what is sealed: two held answers read alike."""
    return {(str(m.get("role")), str(m.get("content") or "").strip(), str(m.get("sealed") or "")) for m in messages if isinstance(m, dict)}


class Chats(Kind):
    name = "conversation"
    said = "chat"
    model = Conversation
    binned = False
    returns = True
    heavy = True
    owns = ()

    def changed(self, row: Conversation) -> Any:
        return row.updated_at

    def record(self, row: Conversation) -> dict[str, Any]:
        return {"title": row.title, "pinned": bool(row.pinned), "folder": row.folder or "", "archived_at": iso(row.archived_at),
                "forked_at": row.forked_at_turn, **({"sealed_title": row.sealed_title} if row.sealed_title else {})}

    def whole(self, session: Session, names: Any, row: Conversation) -> dict[str, Any]:
        def turn(kind: str, number: Any) -> str | None:
            return sync_named.sid(session, names, kind, number)

        def text(words: str) -> str:
            return _LINK.sub(lambda m: m[1] + (turn(_LINKS[m[1]], int(m[2])) or m[2] if m[2].isdigit() else m[2]), words)

        return {**self.record(row), "messages": _carried(json.loads(row.messages or "[]"), turn, text),
                "forked_from": turn("conversation", row.forked_from_id) or ""}

    def values(self, line: dict) -> dict[str, Any]:
        at = line.get("forked_at")
        _turns(line.get("messages"))
        return {"title": str(line.get("title") or "Chat").strip()[:120] or "Chat", "pinned": line.get("pinned") is True,
                "folder": str(line.get("folder") or "").strip()[:60], "archived_at": clock.naive_utc(when(line.get("archived_at"))),
                "forked_at_turn": at if type(at) is int and at >= 0 else None, "sealed_title": str(line.get("sealed_title") or "")}

    def owned_by(self, session: Session, names: Any, line: dict) -> dict[str, int]:
        return {"forked_from_id": sync_named.local(session, names, "conversation", line.get("forked_from"))}

    def arrive(self, session: Session, names: Any, row: Conversation, line: dict) -> None:
        def turn(kind: str, sid: Any) -> int | None:
            return sync_named.local(session, names, kind, sid)

        def text(words: str) -> str:
            return _LINK.sub(lambda m: m[1] + str((None if m[2].isdigit() else turn(_LINKS[m[1]], m[2])) or m[2]), words)

        row.messages = json.dumps(_carried(_turns(line.get("messages")), turn, text), ensure_ascii=False)

    def spare(self, names: Any, mine: dict, theirs: dict) -> dict[str, Any] | None:
        """A chat gone on with on both computers is two chats."""
        return {**mine, "title": f"{mine['title'][:97]} (as it was here)"} if _words(mine["messages"]) - _words(_turns(theirs.get("messages"))) else None

    def words(self, row: Conversation) -> str:
        return row.title[:80]

    def remove(self, session: Session, names: Any, row: Conversation, private: bool) -> bool:
        conversations.delete(session, row)
        return True
