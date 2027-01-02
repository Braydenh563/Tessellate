"""What the import readers hand back (split from app_import so the Readwise and Kindle reader needs no cycle)."""

from __future__ import annotations

import posixpath
from dataclasses import dataclass, field
from datetime import datetime

from tessellate.core import textdecode


@dataclass
class Imported:
    key: str
    title: str
    body: str
    tags: list[str] = field(default_factory=list)
    category: str | None = None
    #: The notebook or folder it sat in (Notion, Evernote, Apple Notes): where it
    #: was kept, which is a hint and nobody's filing here (L-general-803).
    hint: str | None = None
    created: datetime | None = None
    #: Front matter keys other than category and tags, kept in the text.
    path: str = ""
    #: A Tessellate folder's sidecar, every field (`export_folder.read`).
    record: dict | None = None
    #: Its attachments, by the file name the sidecar gives.
    files: dict = field(default_factory=dict)
    #: A task list's (`task_import`): what the preview says of it in place of its
    #: first words, the reminders its dates make, and what the report should say.
    snippet: str = ""
    due: list[dict] = field(default_factory=list)
    said: list[str] = field(default_factory=list)
    #: At the top of a vault that keeps its notes in folders: left unfiled on purpose, so it is not filed by guess.
    left_out_of_folders: bool = False
    #: An Obsidian page's front matter and words as the file has them, for `app_import._by_markdown`.
    as_file: tuple = ()


@dataclass
class ReadResult:
    notes: list[Imported] = field(default_factory=list)
    #: "name: reason", one per file or note left out: the import report lists them.
    skipped: list[str] = field(default_factory=list)
    #: What a source carries besides notes (a Tessellate folder's documents).
    extra: dict = field(default_factory=dict)


def _text(data: bytes) -> str | None:
    """The file's text (`textdecode.decode`), or None for a binary one."""
    text = textdecode.decode(data)[0]
    return None if "\x00" in text else text


def _title_from_body(body: str) -> str:
    for line in body.splitlines():
        line = line.strip().lstrip("#").strip()
        if line:
            return line[:120]
    return ""


def _with_title(title: str, body: str) -> str:
    """The note's text with its title as the first heading, once."""
    body = body.strip()
    if not title:
        return body
    first = body.split("\n", 1)[0].strip().lstrip("#").strip()
    if first.casefold() == title.casefold():
        return body
    return f"# {title}\n\n{body}" if body else f"# {title}"


def _attach(note: Imported, name: str, data: bytes) -> None:
    """Keep `data` as one of the note's attachments (once), under `name` or, when another file has it, "name (2)"."""
    record = note.record = note.record or {}
    held = record.setdefault("attachments", [])
    if any(there is data for there in note.files.values()):
        return
    taken, (stem, suffix), number = {a["filename"] for a in held}, posixpath.splitext(name), 1
    while name in taken:
        number += 1
        name = f"{stem} ({number}){suffix}"
    stored = f"a{len(held)}{posixpath.splitext(name)[1][:12]}"
    held.append({"file": stored, "filename": name})
    note.files[stored] = data
