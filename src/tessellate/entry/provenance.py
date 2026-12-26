"""Where a note came from, said in one word and one label (L-general-13).

Derived from columns every such note already carries, so nothing is
migrated: a clipped page has `source_url`, an imported file or a document
section has `source_path` (the importers set it, see `manager.came_from_outside`),
a note a recording was made into has a `Recording` row with a transcript (a
meeting note typed by hand is not "transcribed", so it gets none), and a note
saved by `/extract/commit` has `origin_document_id` (never `source_path`, which
would mark the person's own document as outside text for the injection guard).
A note typed by hand has none of them and gets no kind.
"""

from __future__ import annotations

import hashlib
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import crypto
from tessellate.core.database import Document, Recording

#: What the document importer (markitdown) takes beyond plain text and markdown.
#: A section of one of these is "extracted from a document"; a `.md` or `.txt`
#: from a folder import is "imported from a file".
DOCUMENT_SUFFIXES = frozenset(
    {"pdf", "doc", "docx", "odt", "rtf", "epub", "ppt", "pptx", "odp", "xls", "xlsx", "ods", "html", "htm"}
)

#: The apps `entry/app_import.py` writes as `<app>:<key>` into `source_path`.
APP_LABELS = {
    "notion": "Notion",
    "obsidian": "Obsidian",
    "evernote": "Evernote",
    "apple": "Apple Notes",
    "keep": "Google Keep",
    "memorymap": "a Tessellate folder",
    "readwise": "Readwise",
    "kindle": "Kindle",
    "tasks": "a task list",
}


def transcribed_ids(session: Session, ids: list[int]) -> set[int]:
    """Which of these notes have a recording with a transcript, in one query."""
    if not ids:
        return set()
    found: set[int] = set()
    for at in range(0, len(ids), 500):
        rows = session.execute(
            select(Recording.entry_id)
            .where(
                Recording.entry_id.in_(ids[at : at + 500]),
                Recording.deleted_at.is_(None),
                Recording.segments.not_in(("", "[]")),
            )
            .distinct()
        )
        found.update(row[0] for row in rows)
    return found


def origin_label(session: Session, document_id: int | None) -> str:
    """The words for a note extracted from a document: its title while the
    document exists, a generic phrase once it is deleted (L-general-42)."""
    if document_id is None:
        return ""
    document = session.get(Document, document_id)
    title = (document.title or "").strip() if document is not None else ""
    return f"Extracted from {title}" if title else "Extracted from a document"


#: Marks a `source_path` that no longer says what the file was called.
SEALED_PATH = "#sealed-"


def hidden_path(path: str | None) -> str:
    """What a private note remembers instead of its file's name, which is often
    its first words: the app (kept for "Imported from") and a digest of the whole
    name, so importing the same file again still finds it. An MCP marker names a
    client, not the note, and stays."""
    path = path or ""
    app, sep, _ = path.partition(":")
    if not path or app == "mcp" or SEALED_PATH in path:
        return path
    digest = hashlib.sha256(path.encode("utf-8")).hexdigest()[:32]
    return f"{app + ':' if sep and app in APP_LABELS else ''}{SEALED_PATH}{digest}"


def sealed_path(path: str | None, key: bytes) -> str:
    """`hidden_path` with the name itself encrypted after the digest, so making the
    note readable again (`opened_path`) gives `[[wiki links]]` their name back."""
    path = path or ""
    hidden = hidden_path(path)
    return hidden if hidden == path else f"{hidden}:{crypto.encrypt(key, path)}"


def path_key(stored: str | None) -> str:
    """What two paths are compared by: a sealed one without its encrypted name."""
    stored = stored or ""
    at = stored.find(SEALED_PATH)
    return stored if at < 0 else stored[: at + len(SEALED_PATH) + 32]


def opened_path(stored: str | None, key: bytes) -> str:
    """The path as it was before sealing; `stored` when it holds no name to open."""
    stored = stored or ""
    token = stored[len(path_key(stored)) + 1 :]
    if SEALED_PATH not in stored or not token:
        return stored
    try:
        return crypto.decrypt(key, token)
    except crypto.DecryptionError:
        return stored


def source_kind(
    source_url: str | None, source_path: str | None, transcribed: bool = False, origin: str = ""
) -> tuple[str, str]:
    """`(kind, label)`, kind one of "url", "document", "file", "audio" or "" for
    a note typed by hand. `origin` is `origin_label`'s words, set when the
    note was extracted from a document of the notebook. The label is sentence case and says the origin."""
    if source_url:
        host = (urlparse(source_url).hostname or "").removeprefix("www.")
        return "url", f"Clipped from {host}" if host else "Clipped from a web page"
    if origin:
        return "document", origin
    path = (source_path or "").strip()
    if path:
        app, _, key = path.partition(":")
        if key and app in APP_LABELS:
            return "file", f"Imported from {APP_LABELS[app]}"
        if path.startswith(SEALED_PATH):
            return "file", "Imported from a file"
        #: "dropped:<name>" is a file dropped on the page: its own name is what it came from.
        name = path.removeprefix("dropped:").rsplit("/", 1)[-1]
        suffix = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if name == "document":
            return "document", "Extracted from a document"
        if suffix in DOCUMENT_SUFFIXES:
            return "document", f"Extracted from {name}"
        return "file", f"Imported from {name}"
    if transcribed:
        return "audio", "Transcribed from audio"
    return "", ""
