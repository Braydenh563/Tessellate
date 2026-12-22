"""What the import readers hand back (split from app_import so the Readwise and Kindle reader needs no cycle)."""

from __future__ import annotations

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
