"""The whole notebook as a folder of markdown, and that folder back in
(WORLD_CLASS_PLAN 25b, Brief 48).

The other exports each answer one question: the JSON is the rows, the
markdown zip is notes for Obsidian, the backup is this app's own database.
None was a notebook a person could open in a file manager, read, and bring
back whole: attachments were left behind and dates, pins, links and
reminders were lost on the way in again. This writes, inside one zip:

    index.json                         the manifest: format, counts, every file
    notes/<category>/<title>.md        the note, front matter for what
                                       markdown cannot say
    notes/<category>/<title>.json      the sidecar: every field of the note
    attachments/<name>                 the notes' files, linked from each .md, each once under its own name
    notes/_recycle-bin/...             binned notes, never silently dropped
    documents/<title>.md, .json        each document and its sidecar
    documents/_recycle-bin/...         binned documents, like binned notes
    boards/<title>.json, .canvas       each board: its note and its canvas,
                                       and the same as an open JSON Canvas
    media/, recordings/, bookmarks.json  what the Library keeps (`folder_files`)

**The names are for other apps** (`vault_export`): a title once in the whole
folder, so a `[[link]]` in the reading copy finds its file in Obsidian. An
export from before 2026-12-27 has the id in front; both read back, since the
id is the sidecar's.

**The sidecar wins.** On the way in (`read`, the "memorymap" source of
`app_import.read`) a note with a readable sidecar is restored from it field
by field; front matter is only the fallback for a note someone wrote by
hand into the folder. `ENTRY_LEFT_OUT` names every column the sidecar does
not carry and why, and a test fails when a new column is in neither list.

**Ids are this notebook's.** The import makes new rows and maps the old ids
to them (`idmap`), so links, reminders, a note's parent and a board's cards
point at the right notes in a notebook that already had others.
"""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, unquote

from tessellate.core import clock, sealed_files
from tessellate.core.jsontext import json_dict
from tessellate.entry import folder_files, folder_refs, folder_rest, import_files, manager, manager_wiki, vault_export, vault_import
from tessellate.entry.import_spaces import space_for
from tessellate.entry.rows import _decoded, _json, _keep_updated, _parsed, _restore, _row, back_from_bin, day_of, live_first

FORMAT = "memorymap-folder"
VERSION = 1
MANIFEST = "index.json"
#: What the reading copy was when written, in its sidecar: one that differs was edited since, in another app.
COPY = "copy"
ATTACHMENTS_MARK = "<!-- memorymap:attachments -->"
BIN_FOLDER = vault_export.BIN_FOLDER

#: Entry columns the sidecar does not carry, with the reason. Everything else
#: is written under its own name.
ENTRY_LEFT_OUT = {
    "id": "carried as the note's old id, mapped to a new one on import",
    "content": "carried as readable text",
    "category_id": "carried as the category's name",
    "tags": "carried as a list",
    "workspace_id": "carried as `space` (its name and icon); a default-space note lands in the space open",
    "access_count": "how often this install opened it",
    "last_opened_at": "when this install last opened it",
    "entities_extracted_at": "a pass's bookmark; the pass reads the note again",
    "suggested_tags": "the filer's working state, worked out again",
    "filing_state": "the filer's working state",
    "filing_similar_id": "the filer's working state",
    "filing_proposal": "the filer's working state",
    "client_key": "the offline queue's key, unique to one install",
}
#: Sub-row columns never carried: their own ids (new on import) and the space.
_ROW_LEFT_OUT = {"id", "workspace_id"}


def _safe_name(name: str) -> str:
    base = posixpath.basename((name or "").replace("\\", "/"))
    cleaned = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "", base).strip(" .")
    return cleaned[:120] or "file"


def _sha256_file(path: Path) -> str | None:
    """The file's identity in the manifest. SHA-256 since 2026-11-22: SHA-1 over a sealed file's
    plain bytes sent CodeQL's weak-hash query on a ten-minute path walk; archives
    made before carry `sha1`, which restore skips like this."""
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    if sealed_files.is_sealed(path):
        try:
            digest.update(sealed_files.read(path))
        except sealed_files.SealedError:
            return None
        return digest.hexdigest()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --- the records: one function per kind, shared by export and the round-trip test


def _readable(entry) -> tuple[str, bool]:  # noqa: ANN001
    """The note's text, and whether it is still sealed. A private note is
    exported readable while the vault is open (as the JSON export does);
    with it locked its sealed text is carried as is, so nothing is lost and
    nothing is opened."""
    from tessellate.core import crypto, vault
    from tessellate.entry import manager_text

    if crypto.is_encrypted(entry.content) and vault.key() is None:
        return entry.content, True
    return manager_text.readable_content(entry), False


def _attachment_names(attachments: list) -> list[str]:
    """One file name per attachment, unique within the note's folder."""
    names: list[str] = []
    for attachment in attachments:
        name = _safe_name(attachment.filename)
        stem, ext = posixpath.splitext(name)
        candidate, n = name, 2
        while candidate in names:
            candidate, n = f"{stem}-{n}{ext}", n + 1
        names.append(candidate)
    return names


def _placed(shelf: vault_export.Shelf, attachment: dict, path: Path) -> tuple[str, bool]:
    name = vault_export.file_name(attachment.get("filename") or attachment["file"])
    return shelf.place(folder_files.ATTACHMENTS, name, lambda: attachment.get("sha256") or _sha256_file(path))


def _attachment_record(attachment, name: str, uploads_dir: Path) -> dict:  # noqa: ANN001
    record = _row(attachment, _ROW_LEFT_OUT | {"entry_id", "stored_name"})
    record["id"] = attachment.id  # a map's card names the file by it (`entry/folder_refs.py`)
    record["file"] = name
    record["sha256"] = _sha256_file(uploads_dir / attachment.stored_name)
    return record


def _link_record(link) -> dict:  # noqa: ANN001
    return _row(link, _ROW_LEFT_OUT | {"source_entry_id"})


def _reminder_record(reminder) -> dict:  # noqa: ANN001
    return _row(reminder, _ROW_LEFT_OUT | {"entry_id", "document_id"})


@dataclass
class _Related:
    """Every row hanging off a note or document, fetched once per export."""

    category: dict = field(default_factory=dict)
    attachments: dict = field(default_factory=dict)
    links: dict = field(default_factory=dict)
    reminders: dict = field(default_factory=dict)
    doc_reminders: dict = field(default_factory=dict)
    doc_links: dict = field(default_factory=dict)
    #: space id to {name, icon, is_private}; the default space is not listed.
    spaces: dict = field(default_factory=dict)
    #: Where a person also put each note, and its groups (L-world-class-172, 173): note id to names.
    also_in: dict = field(default_factory=dict)
    groups: dict = field(default_factory=dict)
    #: What the person said of each note's promises: note id to marks (`repo/promises.py`).
    promise_marks: dict = field(default_factory=dict)
    #: The Library's pictures in this folder, stored name to its name there: the reading copies point at them.
    media: dict = field(default_factory=dict)


def _grouped(rows: list, key: str) -> dict:
    out: dict = {}
    for row in rows:
        out.setdefault(getattr(row, key), []).append(row)
    return out


def _related(session) -> _Related:  # noqa: ANN001
    from sqlalchemy import select

    from tessellate.core.database import (
        Attachment,
        Category,
        DocumentLink,
        Entry,
        EntryLink,
        Reminder,
    )
    from tessellate.repo import memberships, promises

    reminders = list(session.scalars(select(Reminder).order_by(Reminder.id)))
    every = list(session.execute(select(Entry.id, Entry.category_id)))
    return _Related(
        also_in=memberships.also_in_bulk(session, every),
        groups=memberships.groups_bulk(session, [e.id for e in every]),
        promise_marks=promises.carried(session),
        category={c.id: c.name for c in session.scalars(select(Category))},
        attachments=_grouped(list(session.scalars(select(Attachment).order_by(Attachment.id))), "entry_id"),
        links=_grouped(list(session.scalars(select(EntryLink).order_by(EntryLink.id))), "source_entry_id"),
        reminders=_grouped([r for r in reminders if r.entry_id is not None], "entry_id"),
        doc_reminders=_grouped([r for r in reminders if r.document_id is not None], "document_id"),
        doc_links=_grouped(list(session.scalars(select(DocumentLink).order_by(DocumentLink.id))), "document_id"),
        spaces=folder_rest.space_names(session),
    )


def _opened_name(stored: str | None) -> str | None:
    """The export is readable, so a sealed note's file name goes out readable too."""
    from tessellate.core import vault
    from tessellate.entry import provenance

    return provenance.opened_path(stored, vault.key()) if vault.key() else stored


def note_record(entry, related: _Related, uploads_dir: Path) -> dict:  # noqa: ANN001
    """The sidecar of one note: every field, with what hangs off it."""
    from tessellate.entry import manager

    text, sealed = _readable(entry)
    # SEC-A2: a locked private note's files are plain bytes on disk; they stay out.
    attachments = [] if manager.note_is_sealed(entry.is_private) else related.attachments.get(entry.id, [])
    record = {"id": entry.id, "content": text, "sealed": sealed,
              "category": related.category.get(entry.category_id, manager.UNCATEGORISED),
              "also_in": related.also_in.get(entry.id, []), "groups": related.groups.get(entry.id, []),
              "tags": manager.entry_tags(entry),
              "space": related.spaces.get(entry.workspace_id)}
    if sealed and (record["space"] or {}).get("is_private"):
        #: L-world-class-871: sealed text beside a plain space name would list the private spaces.
        record["space"] = {"is_private": True}
    record.update(_row(entry, ENTRY_LEFT_OUT))
    if not sealed and entry.is_private:
        record["source_path"] = _opened_name(entry.source_path)
    record["attachments"] = [
        _attachment_record(a, name, uploads_dir) for a, name in zip(attachments, _attachment_names(attachments))
    ]
    record["links"] = [_link_record(link) for link in related.links.get(entry.id, [])]
    record["reminders"] = [_reminder_record(r) for r in related.reminders.get(entry.id, [])]
    if sealed:  # and one an older version left plain, before the first unlock seals it
        record["reminders"] = [{**r, "text": "A private reminder", "description": "", "location": "", "people": "[]"} for r in record["reminders"]]
    record["promise_marks"] = [] if sealed else related.promise_marks.get(entry.id, [])
    return record


def document_record(document, related: _Related) -> dict:  # noqa: ANN001
    record = {"id": document.id, **_row(document, _ROW_LEFT_OUT)}
    record["notes"] = [link.entry_id for link in related.doc_links.get(document.id, [])]
    record["reminders"] = [_reminder_record(r) for r in related.doc_reminders.get(document.id, [])]
    return record


def board_canvas(session, board_id: int, gone=frozenset()) -> dict:  # noqa: ANN001
    """A board's cards, drawings and shapes. A shape's parent is named by its
    place in the list, since shape ids are new on import."""
    from sqlalchemy import select

    from tessellate.core.database import WhiteboardNode, WhiteboardObject, WhiteboardSketch

    def rows(model) -> list:  # noqa: ANN001
        return list(session.scalars(select(model).where(model.board_id == board_id).order_by(model.id)))

    objects = rows(WhiteboardObject)
    nodes, sketches = [n for n in rows(WhiteboardNode) if n.entry_id not in gone], rows(WhiteboardSketch)
    place = {obj.id: i for i, obj in enumerate(objects)}
    shapes = []
    for obj in objects:
        record = _row(obj, _ROW_LEFT_OUT | {"board_id"})
        record["parent_id"] = place.get(obj.parent_id) if obj.parent_id is not None else None
        shapes.append(record)
    #: **A connector's two ends by place** (OPEN row 812): its data names the
    #: items it joins by id, and every id is new on import, so a connector
    #: came back joined to whatever had those numbers. Each end is also
    #: written as its kind and its place in that kind's list, which the import
    #: turns back into the new ids.
    places = {
        "node": {row.id: i for i, row in enumerate(nodes)},
        "object": place,
        "sketch": {row.id: i for i, row in enumerate(sketches)},
    }
    lines = []
    for sketch in sketches:
        record = _row(sketch, _ROW_LEFT_OUT | {"board_id"})
        ends = _link_ends(sketch.data, places)
        if ends:
            record["ends"] = ends
        lines.append(record)
    return {
        "nodes": [_row(node, _ROW_LEFT_OUT | {"board_id"}) for node in nodes],
        "sketches": lines,
        "objects": shapes,
    }


def _link_ends(data: str | None, places: dict) -> dict | None:
    """A connector's ends as {"source": [kind, place], ...}, or None for a
    drawing that joins nothing. An end on an item not on this board is left
    out, as it would be dangling either way."""
    try:
        parsed = json.loads(data or "")
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    ends = {}
    for side in ("source", "target"):
        item = parsed.get(f"{side}Id")
        if item is None:
            continue
        kind = parsed.get(f"{side}Kind") or "node"
        at = places.get(kind, {}).get(item)
        if at is not None:
            ends[side] = [kind, at]
    return ends or None


def snapshot(session, uploads_dir: Path) -> dict:  # noqa: ANN001
    """Every record the export writes, keyed by id: what the round-trip test
    compares, field by field, before and after. Rows come from the one
    export walker (`repo/content.walk`), as the export's do."""
    from tessellate.repo.content import walk

    related = _related(session)
    notes, boards, documents = {}, {}, {}
    for adapter, row in walk(session, ("note", "board", "document")):
        if adapter.kind == "document":
            documents[row.id] = document_record(row, related)
            continue
        record = note_record(row, related, uploads_dir)
        if adapter.kind == "board":
            record["canvas"] = board_canvas(session, row.id)
            boards[row.id] = record
        else:
            notes[row.id] = record
    return {"notes": notes, "boards": boards, "documents": documents}


# --- the export ------------------------------------------------------------------


def _front_matter(record: dict) -> tuple[list[str], str]:
    """The front matter lines and the body: the app's fields, then the note's
    own properties block folded into the same one (KG4), as the markdown
    export writes it."""
    from tessellate.entry import properties as note_properties

    front = ["---", note_properties._line("category", record["category"]), f"created: {record['created_at']}"]
    if record["tags"]:
        front.append(note_properties._line("tags", record["tags"]))
    if record.get("pinned"):
        front.append("pinned: true")
    front += ["private: true"] if record.get("is_private") else []  # so importing keeps it private
    text = record["content"]
    end = 0 if record["sealed"] else note_properties.block_end(text)
    if end:
        front.extend(line for line in text[:end].rstrip("\n").split("\n")[1:-1] if line.strip())
        text = text[end:].lstrip("\n")
    front.append("---")
    return front, text


def _own_file(record: dict, named):  # noqa: ANN001, ANN202
    """`named`, with a file on the note itself by its name in the folder: ten notes may each hold their own `plan.png`."""
    own = {a["file"].lower(): posixpath.basename(a["at"]) for a in record["attachments"]}
    return lambda target, whole=False: own[target.lower()] if target.lower() in own else named(target, whole=whole)


def note_markdown(record: dict, up: str, named=lambda target, whole=False: None) -> str:  # noqa: ANN001
    """`up`: the way from the page to the top of the folder."""
    front, text = _front_matter(record)
    text = text if record["sealed"] else vault_export.linked(text, _own_file(record, named))
    body = "\n".join(front) + f"\n\n{text}\n"
    if record["attachments"]:
        lines = [f"- [{a['file']}]({up}{quote(a['at'])})" for a in record["attachments"]]
        body += f"\n{ATTACHMENTS_MARK}\n" + "\n".join(lines) + "\n"
    return body


def _named_files(session, related: _Related, entries: list, documents: list) -> vault_export.Files:  # noqa: ANN001
    """Every path before the first is written: a link names a file further on."""
    rows = []
    for adapter, entry in entries:
        kept = vault_export.folder_path(related.category.get(entry.category_id, manager.UNCATEGORISED))
        folder = "boards" if adapter.kind == "board" else f"notes/{BIN_FOLDER if entry.is_deleted else kept}"
        rows.append(vault_export.note_row(entry, folder, board=adapter.kind == "board"))
    for document in documents:
        folder = f"documents/{BIN_FOLDER}" if document.deleted_at else "documents"
        rows.append(vault_export.Row("document", document.id, folder, document.title or "", linkable=False, binned=bool(document.deleted_at)))
    return vault_export.Files(session, rows, related.media)


def _write_note(  # noqa: PLR0913
    archive: zipfile.ZipFile, record: dict, uploads_dir: Path, stored: dict, files: vault_export.Files, shelf: vault_export.Shelf
) -> tuple[dict, list[str]]:
    """The note's page, sidecar and files. Returns its manifest row and the
    attachments whose file was missing from the uploads folder."""
    base = files.base["note", record["id"]]
    placed = []
    for attachment in record["attachments"]:
        path = uploads_dir / stored[(record["id"], attachment["file"])]
        attachment["at"], new = _placed(shelf, attachment, path)
        placed.append((attachment["at"], path, new))
    copy = folder_files.pointed(note_markdown(record, "../" * base.count("/"), files.named), base, files.media)
    record = record if record["sealed"] else {**record, COPY: vault_export.stamp(copy)}
    archive.writestr(f"{base}.md", copy)
    archive.writestr(f"{base}.json", json.dumps(record, ensure_ascii=False, indent=1))
    written, missing = [], []
    for member, path, new in placed:
        if not new:  # the same file of the same name is in the folder already
            written.append(member)
        elif path.is_file() and not sealed_files.is_sealed(path):
            archive.write(path, member)
            written.append(member)
        elif path.is_file():
            # An open private space the person chose to export: its notes
            # go out readable, so its files do too (L-world-class-52).
            try:
                archive.writestr(member, sealed_files.read(path))
                written.append(member)
            except sealed_files.SealedError:
                missing.append(member)
        else:
            missing.append(member)
    return {"id": record["id"], "md": f"{base}.md", "sidecar": f"{base}.json", "attachments": written}, missing


def _write_board(archive: zipfile.ZipFile, record: dict, files: vault_export.Files) -> dict:
    base = files.base["note", record["id"]]
    archive.writestr(f"{base}.json", json.dumps(record, ensure_ascii=False, indent=1))
    if not record.get("is_private"):
        archive.writestr(f"{base}{vault_import.CANVAS}", vault_export.canvas(record["canvas"], files.path_of))
    return {"id": record["id"], "file": f"{base}.json"}


def _stored_names(related: _Related) -> dict:
    """(note id, exported file name) to the stored name in `uploads/`."""
    out = {}
    for entry_id, attachments in related.attachments.items():
        for attachment, name in zip(attachments, _attachment_names(attachments)):
            out[(entry_id, name)] = attachment.stored_name
    return out


@dataclass
class ExportResult:
    manifest: dict
    missing: list[str]
    seconds: float


def _categories(session) -> list[dict]:  # noqa: ANN001
    from sqlalchemy import select

    from tessellate.core.database import Category

    return [{"name": c.name, "description": c.description, "colour": c.colour, "icon": c.icon, "auto_icon": c.auto_icon}
            for c in session.scalars(select(Category).order_by(Category.id))]


def _write_documents(archive: zipfile.ZipFile, documents: list, related: _Related, files: vault_export.Files) -> list[dict]:
    rows = []
    for document in documents:
        record = document_record(document, related)
        base = files.base["document", document.id]
        copy = folder_files.pointed(vault_export.linked(document.content or "", files.named), base, related.media)
        record[COPY] = vault_export.stamp(copy)
        archive.writestr(f"{base}.md", copy)
        archive.writestr(f"{base}.json", json.dumps(record, ensure_ascii=False, indent=1))
        rows.append({"id": document.id, "md": f"{base}.md", "sidecar": f"{base}.json"})
    return rows


def export(session, uploads_dir: Path, archive: zipfile.ZipFile, progress=None, leave_private=False) -> ExportResult:  # noqa: ANN001
    """Write the whole notebook into `archive`. `progress(done, total)` is
    called after every note, for the job's bar."""
    from tessellate import __version__
    from tessellate.repo.content import walk

    t0 = time.perf_counter()
    related = _related(session)
    stored = _stored_names(related)
    entries = list(walk(session, ("note", "board")))
    gone = {e.id for _adapter, e in entries if e.is_private} if leave_private else set()  # left out, links and cards with them
    entries = [pair for pair in entries if pair[1].id not in gone]
    related.links.update({at: [ln for ln in found if ln.target_entry_id not in gone] for at, found in related.links.items()})
    kept = folder_files.kept(session, related.spaces, gone, leave_private)
    shelf = vault_export.Shelf()
    related.media = folder_files.shelved(kept, shelf, _sha256_file)
    papers = [document for _adapter, document in walk(session, ("document",))]
    files = _named_files(session, related, entries, papers)
    shelf.reserve(posixpath.basename(base) + ".md" for base in files.base.values())
    notes, boards, missing = [], [], []
    for done, (adapter, entry) in enumerate(entries, 1):
        record = note_record(entry, related, uploads_dir)
        if adapter.kind == "board":
            record["canvas"] = board_canvas(session, entry.id, gone)
            boards.append(_write_board(archive, record, files))
        else:
            row, lost = _write_note(archive, record, uploads_dir, stored, files, shelf)
            notes.append(row)
            missing.extend(lost)
        if progress is not None:
            progress(done, len(entries))
    documents = _write_documents(archive, papers, related, files)
    rest = folder_rest.export(session, archive, related.spaces, kept, missing, related.media)
    manifest = {
        "format": FORMAT, "version": VERSION, "app_version": __version__,
        "exported_at": clock.utc().astimezone().isoformat(),
        "counts": {"notes": len(notes), "boards": len(boards), "documents": len(documents),
                   "attachments": sum(len(n["attachments"]) for n in notes), "missing": len(missing), **rest},
        "categories": _categories(session),
        "notes": notes, "boards": boards, "documents": documents, "missing": missing,
        "left_out": folder_files.left_out(session, kept),
    }
    archive.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=1))
    return ExportResult(manifest=manifest, missing=missing, seconds=time.perf_counter() - t0)


# --- the folder back in: the "memorymap" source of `app_import.read` ---------------

#: One attachment may be as large as an upload is (`routes_files.MAX_FILE_BYTES`).
MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024


def _prefix(names: list[str]) -> str:
    """The folder the export sits in inside the zip ("" or "name/"): where
    `index.json` is, else where `notes/` starts."""
    for name in names:
        if posixpath.basename(name) == MANIFEST:
            return name[: -len(MANIFEST)]
    for name in names:
        at = name.find("notes/")
        if at == 0 or (at > 0 and name[at - 1] == "/"):
            return name[:at]
    return ""


def strip_attachments(body: str) -> str:
    at = body.find(ATTACHMENTS_MARK)
    return body[:at].rstrip() if at >= 0 else body


@dataclass
class _Parts:
    """One note's (or document's) files, by the path without its suffix."""

    md: bytes | None = None
    sidecar: bytes | None = None
    files: dict = field(default_factory=dict)


def _a_file(rel: str, bases: set[str]) -> str | None:
    if rel.startswith(folder_files.ATTACHMENTS):
        return "files"
    #: Its record is beside it, so a `.md` here is a file the Library keeps, not a page.
    return "kept" if rel.startswith(folder_files.MEDIA) and rel in bases else None


def _place(rel: str, data: bytes, bases: set[str], groups: dict) -> bool:
    """File one member under its note, document or board. False when it is
    none of them."""
    base, ext = posixpath.splitext(rel)
    if rel.startswith("boards/") and ext in (".json", vault_import.CANVAS):
        if ext == ".json":  # the canvas beside it is the same board for another app
            groups["boards"][base] = data
    elif (kept := _a_file(rel, bases)) is not None:
        groups[kept][rel] = data
    elif rel.startswith("notes/") and posixpath.dirname(rel) in bases:
        #: Before the note test: an attached `.json` or `.md` is a file.
        groups["notes"].setdefault(posixpath.dirname(rel), _Parts()).files[posixpath.basename(rel)] = data
    elif (ext == ".md" and "/." not in f"/{rel}") and not rel.startswith(("documents/", "chats/", "reminders")):
        #: A page written there by another app is a note too.
        groups["notes"].setdefault(base, _Parts()).md = data
    elif rel.startswith(("notes/", "documents/")) and ext in (".md", ".json"):
        parts = groups["notes" if rel.startswith("notes/") else "documents"].setdefault(base, _Parts())
        setattr(parts, "md" if ext == ".md" else "sidecar", data)
    else:
        return folder_rest.place(rel, base, ext, data, groups)
    return True


def ours(files: list[tuple[str, bytes]]) -> bool:
    """Whether these are a folder this notebook exported: it holds our manifest."""
    return any(posixpath.basename(name) == MANIFEST and vault_import.said(data, "format") == FORMAT for name, data in files)


def _group(files: list[tuple[str, bytes]], prefix: str, skipped: list[str]) -> tuple[dict, dict | None]:
    """The notes', documents' and boards' parts, and the manifest."""
    groups: dict = {"notes": {}, "documents": {}, "boards": {}, "chats": {}, "reminders": None, "kept": {}, "files": {}, "used": set()}
    manifest = None
    inside = [(name[len(prefix):], name, data) for name, data in files if name.startswith(prefix)]
    bases = {posixpath.splitext(rel)[0] for rel, _, _ in inside if rel.endswith((".md", ".json"))}
    for name, _ in files:
        if not name.startswith(prefix):
            skipped.append(f"{name}: outside the exported folder")
    for rel, name, data in inside:
        if rel == MANIFEST:
            manifest = _json(data)
            if manifest is None or manifest.get("format") != FORMAT:
                skipped.append(f"{name}: not a Tessellate folder manifest")
                manifest = None
        elif not _place(rel, data, bases, groups):
            skipped.append(f"{name}: not part of a Tessellate folder export")
    return groups, manifest


def _listed(text: str, groups: dict) -> list[dict]:
    """The files the list under a page names, for one with no sidecar."""
    at = text.find(ATTACHMENTS_MARK)
    out = []
    for name, address in re.findall(r"^- \[(.*)\]\(([^()\s]+)\)\s*$", text[at:] if at >= 0 else "", re.MULTILINE):
        member = re.sub(r"^(?:\.\./)+", "", unquote(address))
        if _pooled(member, groups) is not None:
            out.append({"file": name, "filename": name, "at": member})
    return out


def _pooled(member: object, groups: dict):  # noqa: ANN202
    """The bytes of a file a note's record places: one of `attachments/`, or of `media/` when they are the same."""
    if not isinstance(member, str):
        return None
    return groups["files"].get(member) or (groups["kept"].get(member) if member.startswith(folder_files.MEDIA) else None)


def _from_markdown(text: str, parse_frontmatter, media: dict | None = None) -> dict:  # noqa: ANN001
    """A note written into the folder by hand, with no sidecar: what its front
    matter says, the rest at the defaults."""
    meta, body = parse_frontmatter(text) if parse_frontmatter else ({}, text)
    created = meta.get("created")
    return {"content": folder_files.addressed(strip_attachments(body), media).strip(), "sealed": False, "category": meta.get("category"),
            "tags": list(meta.get("tags") or []), "pinned": bool(meta.get("pinned")),
            "created_at": created.isoformat() if isinstance(created, datetime) else None,
            "attachments": [], "links": [], "reminders": []}


def _note_record(base: str, parts: _Parts, parse_frontmatter, skipped: list[str], groups: dict) -> dict | None:  # noqa: ANN001
    """The sidecar when it reads; the markdown when it does not."""
    record = _json(parts.sidecar) if parts.sidecar is not None else None
    if record is not None and isinstance(record.get("content"), str):
        return record
    if parts.sidecar is not None:
        skipped.append(f"{base}.json: the sidecar could not be read" + (", so the note was read from its markdown" if parts.md else ""))
    text = _decoded(parts.md) if parts.md is not None else None
    if parts.md is not None and text is None:
        skipped.append(f"{base}.md: not a text file")
        return None
    if text is None:
        if parts.sidecar is None:
            skipped.append(f"{base}: attachments with no note beside them")
        return None
    record = _from_markdown(text, parse_frontmatter, groups["media"])
    if not record["content"]:
        skipped.append(f"{base}.md: empty")
        return None
    record["attachments"] = [{"file": name, "filename": name} for name in sorted(parts.files)] + _listed(text, groups)
    return record


def _titles(groups: dict) -> dict[str, str]:
    """Each note's and board's file name to what the note is called, for the links of a copy that was edited."""
    out = {}
    for base, parts in groups["notes"].items():
        record = _json(parts.sidecar) if parts.sidecar is not None else None
        if record and not record.get("sealed"):
            out[posixpath.basename(base).lower()] = manager_wiki.opening_name(record.get("content"))
    for base, data in groups["boards"].items():
        out[f"{posixpath.basename(base)}{vault_import.CANVAS}".lower()] = manager_wiki.opening_name((_json(data) or {}).get("content"))
    return {name: title for name, title in out.items() if title}


def _edited(base: str, parts: _Parts, record: dict | None, groups: dict) -> str | None:
    """The reading copy, when it was changed after the export, with its links as the app writes them."""
    copy = _decoded(parts.md) if record and record.get(COPY) and parts.md is not None else None
    if copy is None or vault_export.stamp(copy) == record[COPY]:
        return None
    if "titles" not in groups:
        groups["titles"] = _titles(groups)
    #: Its own files by their names on the note again, whatever the folder numbered them.
    own = {posixpath.basename(a["at"]).lower(): a["file"] for a in record.get("attachments") or [] if a.get("at") and a.get("file")}
    return vault_export.unlinked(copy, posixpath.basename(base), {**groups["titles"], **own})


def _with_edits(record: dict, copy: str, parts: _Parts, parse_frontmatter, media: dict) -> dict:  # noqa: ANN001
    """The note as it was, with the words, properties and new files of a copy edited in another app. What the front
    matter says of the app's own fields (category, tags, pin) stays the sidecar's, which knows them whole."""
    now = _from_markdown(copy, parse_frontmatter, media)
    if not now["content"]:
        return record
    known = {attachment.get("file") for attachment in record.get("attachments") or []}
    added = [{"file": name, "filename": name} for name in sorted(set(parts.files) - known)]
    return {**record, "content": now["content"], "was": record.get("content"), "attachments": [*(record.get("attachments") or []), *added]}


def _imported(base: str, record: dict, parts: _Parts, skipped: list[str], groups: dict) -> dict:
    """One note as `app_import.Imported`'s fields (built there: this module
    is imported by that one, never the other way)."""
    files = {}
    for attachment in record.get("attachments") or []:
        #: `at`: its place in the folder. Without one, it lies beside the page, as exports before 2026-12-27 had it.
        data = _pooled(attachment.get("at"), groups)
        groups["used"].add(attachment.get("at"))
        if data is None:
            data = parts.files.get(attachment.get("file"))
        if data is None:
            skipped.append(f"{attachment.get('at') or posixpath.join(base, str(attachment.get('file')))}: attachment missing from the folder")
        elif len(data) > MAX_ATTACHMENT_BYTES:
            skipped.append(f"{base}/{attachment.get('file')}: larger than 50 MB")
        else:
            files[attachment["file"]] = data
    created = _parsed("created_at", record.get("created_at"))
    if isinstance(created, datetime) and created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)  # the database's own reading of a naive stamp
    return {"key": str(record.get("id") or base), "title": posixpath.basename(base), "body": record["content"],
            "tags": list(record.get("tags") or []), "category": record.get("category"), "created": created,
            "path": base, "record": record, "files": files}


def _documents_in(documents: dict, groups: dict, skipped: list[str]) -> list[dict]:
    out = []
    for base in sorted(documents):
        record = _json(documents[base].sidecar) if documents[base].sidecar else None
        text = _decoded(documents[base].md) if documents[base].md is not None else None
        if record is None and text is None:
            skipped.append(f"{base}: the document could not be read")
            continue
        if (copy := _edited(base, documents[base], record, groups)) is not None:
            record["content"] = folder_files.addressed(copy, groups["media"])
        words = folder_files.addressed(text or "", groups["media"])
        out.append(record or {"title": posixpath.basename(base), "content": words, "file_type": "md"})
    return out


def read(files: list[tuple[str, bytes]], parse_frontmatter=None) -> tuple[list[dict], list[str], dict]:  # noqa: ANN001
    """The folder an export wrote: notes and boards as `Imported` fields
    with their sidecar in `record`, what was left out and why, and the
    documents and the manifest's categories."""
    skipped: list[str] = []
    notes: list[dict] = []
    groups, manifest = _group(files, _prefix([name for name, _ in files]), skipped)
    kept = folder_files.read(groups["kept"], skipped)
    groups["media"] = {record["member"]: record["filename"] for record in reversed(kept["media"])}
    for base in sorted(groups["notes"]):
        parts = groups["notes"][base]
        record = _note_record(base, parts, parse_frontmatter, skipped, groups)
        if (copy := _edited(base, parts, record, groups)) is not None:
            record = _with_edits(record, copy, parts, parse_frontmatter, groups["media"])
        if record is not None:
            notes.append(_imported(base, record, parts, skipped, groups))
    for base in sorted(groups["boards"]):
        record = _json(groups["boards"][base])
        if record is None or not isinstance(record.get("content"), str):
            skipped.append(f"{base}.json: the board could not be read")
            continue
        notes.append(_imported(base, record, _Parts(), skipped, groups))
    skipped += [f"{name}: no note in the folder holds it" for name in sorted(set(groups["files"]) - groups["used"])]
    extra = {"documents": _documents_in(groups["documents"], groups, skipped),
             "categories": (manifest or {}).get("categories") or [],
             **folder_rest.read(groups["reminders"], groups["chats"], skipped), **kept}
    return notes, skipped, extra


# --- the writer -------------------------------------------------------------------


def _fingerprint(created: object, content: str) -> tuple:
    stamp = created.isoformat() if isinstance(created, datetime) else str(created or "")
    return stamp, hashlib.sha1((content or "").encode()).hexdigest()  # noqa: S324


def _existing_notes(session, notes: list) -> tuple[dict, set[int]]:  # noqa: ANN001
    """Fingerprints of the notes already here, for the import's "already
    here": the same day and the same text is the same note. And which of them
    are in the bin: of two alike, the one that is not is the one here."""
    from sqlalchemy import select

    from tessellate.core.database import Entry

    days = sorted({n.created for n in notes if n.created is not None})
    found: dict = {}
    binned: set[int] = set()
    for at in range(0, len(days), 500):
        for entry in session.scalars(select(Entry).where(Entry.created_at.in_(days[at:at + 500])).order_by(Entry.is_deleted, Entry.id.desc())):
            if entry.is_deleted:
                binned.add(entry.id)
            for said in (entry.content, _readable(entry)[0]):
                found.setdefault(_fingerprint(entry.created_at, said), entry.id)
    #: A page another app wrote into the folder has no day of its own: the same words are the same note.
    bare = sorted({n.body for n in notes if n.created is None})
    for at in range(0, len(bare), 500):
        for entry in session.scalars(select(Entry).where(Entry.content.in_(bare[at:at + 500]), Entry.is_deleted.is_(False))):
            found.setdefault(_fingerprint(None, entry.content), entry.id)
    return found, binned


def _binned_there(record: dict | None) -> bool:
    """Whether the folder holds this one as thrown away: only then does it stay in the bin here."""
    return bool(record and (record.get("is_deleted") or record.get("deleted_at")))


def here(session, notes: list) -> tuple[dict[str, int], dict[str, int]]:  # noqa: ANN001
    """For the preview: the notes already here by their keys, and those whose copy was edited since (key to note id)."""
    found, binned = _existing_notes(session, notes)

    def at(note, words: str) -> int | None:  # noqa: ANN001
        """One in the bin that the folder holds live comes out of it, so it is one still to come."""
        note_id = found.get(_fingerprint(note.created, words))
        return None if note_id in binned and not _binned_there(note.record) else note_id

    edited = {n.key: note_id for n in notes if "was" in (n.record or {}) and (note_id := at(n, n.record["was"])) is not None}
    return {n.key: note_id for n in notes if (note_id := at(n, n.body)) is not None}, edited


#: Columns `_make_entry` sets itself, or the second pass does.
_ENTRY_SKIP = set(ENTRY_LEFT_OUT) | {"parent_id", "is_private"}


def _make_entry(session, record: dict, said: list[str], spaces: dict | None = None):  # noqa: ANN001, ANN202
    from tessellate.core import vault
    from tessellate.entry import frontmatter_keys, manager, manager_private

    #: A page with no front matter names no day: the column's own default, never a null.
    record = {k: v for k, v in record.items() if v or k not in ("created_at", "updated_at")}
    entry = manager.create_entry(session, record["content"], category_name=record.get("category") or manager.UNCATEGORISED,
                                 tags=record.get("tags") or [], ai_confidence=int(record.get("ai_confidence") or 0), commit=False,
                                 dates=not record.get("created_at"))
    _restore(entry, record, _ENTRY_SKIP)
    #: Imported with a space open, everything goes there (`test_export_spaces_private`); from the
    #: default space or All spaces, each note goes back to the space it was exported from (L979).
    opened = session.info.get("workspace_id")
    where = space_for(session, record.get("space"), spaces if spaces is not None else {}) if opened in (None, "default", "all") else None
    if where is not None:
        entry.workspace_id = where
    _fresh_bin_period(entry)
    if record.get("sealed"):
        entry.is_private = True
    elif record.get("is_private") and vault.key() is not None:
        #: Locked, a readable private note never gets here: `import_app` refuses first (sm-1111 row 8).
        manager_private.set_private(session, entry, True)
    if entry.created_at is not None:
        manager.record_dates(session, entry)
    frontmatter_keys.keep_exported_state(session, entry, {k: record.get(k) for k in ("also_in", "groups")})
    return entry


def _fresh_bin_period(entry) -> None:  # noqa: ANN001
    """A binned note that came in already past the bin's days would be purged
    at the next start, so an import would lose what it just made: it gets a
    full period from now instead. `_restore` already restarts every stamp, so this
    is the guard for a record whose `deleted_at` was missing or unreadable."""
    if not entry.is_deleted:
        return
    from tessellate.core import deps
    from tessellate.entry import manager

    days = int(deps.get_config().get_preference("recycle_bin_days", 30))
    now = manager.utcnow()
    binned = entry.deleted_at
    binned = clock.aware_utc(binned)
    if binned is None or binned < now - timedelta(days=days):
        entry.deleted_at = now


def _hang_links(session, entry, record: dict, idmap: dict, said: list[str]) -> None:  # noqa: ANN001
    from tessellate.core.database import EntryLink, Reminder
    from tessellate.repo import promises

    promises.take_in(session, entry.id, record.get("promise_marks"))
    for link in record.get("links") or []:
        target = idmap.get(link.get("target_entry_id"))
        if target is None:
            said.append(f"{record.get('id')}: a link to note {link.get('target_entry_id')}, which is not in the folder")
            continue
        row = EntryLink(source_entry_id=entry.id, target_entry_id=target)
        _restore(row, link, _ROW_LEFT_OUT | {"source_entry_id", "target_entry_id"})
        session.add(row)
    for reminder in record.get("reminders") or []:
        row = Reminder(entry_id=entry.id, text=reminder.get("text") or "", due_at=_parsed("due_at", reminder.get("due_at")))
        _restore(row, reminder, _ROW_LEFT_OUT | {"entry_id", "document_id"})
        session.add(row)


def _hang_canvas(session, board, canvas: dict, idmap: dict, said: list[str], pointed: bool = False) -> None:  # noqa: ANN001, PLR0913
    """`pointed`: a map's nodes name their notes by this notebook's ids already (a sync)."""
    from tessellate.core.database import WhiteboardNode, WhiteboardObject, WhiteboardSketch

    #: Each list kept in step with the export's, a skipped card as None, so a
    #: connector's end by place (`_link_ends`) finds the row that took it.
    cards = _hang_cards(session, board, canvas, idmap, said, WhiteboardNode)
    lines = _hang_rows(session, WhiteboardSketch, board, canvas.get("sketches"), _ROW_LEFT_OUT | {"board_id"})
    shapes = _hang_rows(session, WhiteboardObject, board, canvas.get("objects"), _ROW_LEFT_OUT | {"board_id", "parent_id"})
    session.flush()
    for row, shape in zip(shapes, canvas.get("objects") or []):
        _fix_object_links(row, shape, shapes, board, None if pointed else idmap, said)
    rows = {"node": cards, "object": shapes, "sketch": lines}
    for row, sketch in zip(lines, canvas.get("sketches") or []):
        _hang_connector_ends(row, sketch, rows, board, said)


def _hang_cards(session, board, canvas: dict, idmap: dict, said: list[str], model) -> list:  # noqa: ANN001
    cards = []
    for node in canvas.get("nodes") or []:
        target = idmap.get(node.get("entry_id"))
        if target is None:
            said.append(f"board {board.id}: a card for note {node.get('entry_id')}, which is not in the folder")
            cards.append(None)
            continue
        row = model(board_id=board.id, entry_id=target)
        _restore(row, node, _ROW_LEFT_OUT | {"board_id", "entry_id"})
        session.add(row)
        cards.append(row)
    return cards


def _hang_rows(session, model, board, items, left_out) -> list:  # noqa: ANN001
    """One new row of `model` per exported item, on this board."""
    rows = []
    for item in items or []:
        row = model(board_id=board.id)
        _restore(row, item, left_out)
        session.add(row)
        rows.append(row)
    return rows


def _fix_object_links(row, shape: dict, shapes: list, board, idmap: dict | None, said: list[str]) -> None:  # noqa: ANN001
    """Point an object at its new parent row, and a map's note reference at the new note id."""
    place = shape.get("parent_id")
    changed = False
    if isinstance(place, int) and 0 <= place < len(shapes):
        row.parent_id = shapes[place].id
        changed = True
    #: A map's note reference names a note by id, which is new here too.
    data = _json_dict(row.data)
    if idmap is not None and row.kind == "note" and isinstance(data.get("ref_id"), int):
        new = idmap.get(data["ref_id"])
        if new is None:
            said.append(f"board {board.id}: a map node for note {data['ref_id']}, which is not in the folder")
        elif new != data["ref_id"]:
            row.data = json.dumps(dict(data, ref_id=new))
            changed = True
    if changed:
        _keep_updated(row, shape)


def _hang_connector_ends(row, sketch: dict, rows: dict, board, said: list[str]) -> None:  # noqa: ANN001
    """Rewrite a connector's source and target ids to the rows that took their place."""
    ends = sketch.get("ends")
    if not isinstance(ends, dict):
        return
    data = _json_dict(row.data)
    for side, end in ends.items():
        if side not in ("source", "target") or not isinstance(end, list) or len(end) != 2:
            continue
        kind, at = end
        found = rows.get(kind, [])
        item = found[at] if isinstance(at, int) and 0 <= at < len(found) else None
        if item is None:
            said.append(f"board {board.id}: a connector's {side} end, whose item is not in the folder")
            continue
        data[f"{side}Id"] = item.id
    row.data = json.dumps(data)
    _keep_updated(row, sketch)


def _json_dict(text: str | None) -> dict:
    return json_dict(text)


def _second_pass(session, made: list, idmap: dict, said: list[str]) -> None:  # noqa: ANN001
    """What points at other notes, once every note has its new id."""
    for entry, record in made:
        parent = record.get("parent_id")
        if parent is not None:
            entry.parent_id = idmap.get(parent)
        _hang_links(session, entry, record, idmap, said)
        if record.get("canvas"):
            _hang_canvas(session, entry, record["canvas"], idmap, said)
        _keep_updated(entry, record)


def _held_again(session, held: list, unpointed: set[int], idmap: dict, fresh: set[int]) -> None:  # noqa: ANN001
    """A note already here, or back from the bin, has its links but those to a note that had to be made again: those
    went for good with the one that was purged."""
    for entry, record in held:
        if entry.id in unpointed:
            continue
        lost = [link for link in record.get("links") or [] if idmap.get(link.get("target_entry_id")) in fresh]
        if lost:
            _hang_links(session, entry, {"links": lost}, idmap, [])


def _reminders_back(session, row, record: dict) -> None:  # noqa: ANN001
    """The reminders of a note or a document that came back from the bin and that went there with it."""
    from sqlalchemy import select

    from tessellate.core.database import Document, Reminder
    from tessellate.entry.bin import including_binned

    wanted = {(r.get("text") or "", day_of(_parsed("due_at", r.get("due_at")))): r for r in record.get("reminders") or []}
    if not wanted:
        return
    column = Reminder.document_id if isinstance(row, Document) else Reminder.entry_id
    with including_binned(session):
        here = live_first(session.scalars(select(Reminder).where(column == row.id)), lambda r: (r.text, day_of(r.due_at)))
    for key in wanted.keys() & here.keys():
        back_from_bin(session, "reminder", here[key], wanted[key])


def _existing_documents(session) -> dict:  # noqa: ANN001
    from sqlalchemy import select

    from tessellate.core.database import Document
    from tessellate.entry.bin import including_binned

    #: The bin too: the export carries binned documents, so a re-import merges them.
    with including_binned(session):
        return live_first(session.scalars(select(Document)), lambda d: (_fingerprint(d.created_at, d.content), d.title))


def _write_documents_in(session, records: list[dict], idmap: dict, said: list[str], docmap: dict) -> tuple[int, int]:  # noqa: ANN001
    from tessellate.core.database import Document, DocumentLink, Reminder

    existing, made = _existing_documents(session), []
    binned = {row.id for row in existing.values() if row.deleted_at is not None}  # a page's own sub-pages come back with it
    written = merged = 0
    for record in records:
        key = (_fingerprint(_parsed("created_at", record.get("created_at")), record.get("content") or ""), record.get("title"))
        if key in existing:
            here = existing[key]
            docmap[record.get("id")] = here.id
            if here.id in binned and not _binned_there(record):
                back_from_bin(session, "document", here, record)
                _reminders_back(session, here, record)
                written += 1
            else:
                merged += 1
            continue
        document = Document()
        _restore(document, record, _ROW_LEFT_OUT)
        session.add(document)
        session.flush()
        docmap[record.get("id")] = document.id
        written += 1
        for entry_id in record.get("notes") or []:
            if idmap.get(entry_id) is None:
                said.append(f"document {record.get('title')}: a note {entry_id} not in the folder")
                continue
            session.add(DocumentLink(document_id=document.id, entry_id=idmap[entry_id]))
        for reminder in record.get("reminders") or []:
            row = Reminder(document_id=document.id, text=reminder.get("text") or "", due_at=_parsed("due_at", reminder.get("due_at")))
            _restore(row, reminder, _ROW_LEFT_OUT | {"entry_id", "document_id"})
            session.add(row)
        made.append((document, record))
    for document, record in made:  # once every page has its new id: left as it was, one hung under whatever had the old number here
        document.parent_id = docmap.get(record.get("parent_id"))
        _keep_updated(document, record)
    return written, merged


def _categories_in(session, categories: list[dict]) -> None:  # noqa: ANN001
    from tessellate.entry import category_icons, manager

    for row in categories:
        if not isinstance(row, dict) or not row.get("name"):
            continue
        category = manager.get_or_create_category(session, row["name"])
        category.colour = category.colour or row.get("colour")
        category_icons.bring_in(category, row)
        category.description = category.description or row.get("description")


@dataclass
class Progress:
    """What the writer reports as it goes, and how it is told to stop."""

    stopped: object = None  # () -> bool
    step: object = None  # (done, total) -> None
    every: int = 100


def _edited_here(existing: dict, notes: list) -> set[str]:
    """The keys of the pages edited since they went out whose note is still as it was. Each is filed in `existing`
    under its new words too, so its missing files are put back and it is not made again."""
    keys = set()
    for note in notes:
        if "was" not in (note.record or {}):
            continue
        found = existing.get(_fingerprint(note.created, note.record["was"]))
        if found is not None and _fingerprint(note.created, note.body) not in existing:
            existing[_fingerprint(note.created, note.body)] = found
            keys.add(note.key)
    return keys


def _update(session, entry_id: int, content: str) -> int | None:  # noqa: ANN001
    """Write the edited words into the note; the version that holds the old ones, or None when it is binned or sealed."""
    from tessellate.core.database import Entry
    from tessellate.entry import manager

    entry = session.get(Entry, entry_id)
    if entry is None or entry.is_deleted or entry.is_private:
        return None
    revision = manager.record_revision(session, entry)
    manager.update_entry(session, entry, content=content, by_person=True)
    return revision.id


def _tell(progress: Progress, done: int, total: int) -> None:
    if progress.step is not None and (done % progress.every == 0 or done == total):
        progress.step(done, total)


def _met(session, found: int, note, edited: set, updated: list) -> int:  # noqa: ANN001
    """A note already here: its changed page written into it, or counted as here (1)."""
    if note.key in edited and (revision := _update(session, found, note.body)):
        updated.append((found, revision))
        return 0
    return 1


def _write_first(landing: folder_files.Landing, result, existing: dict, uploads_dir: Path) -> dict[int, int]:  # noqa: ANN001
    """What comes before the notes: the pictures they show, and the files a note already here is missing."""
    folder_files.room_for(result.extra, result.notes)
    folder_files.write_media(landing, result.extra.get("media") or [])
    keyed = [(_fingerprint(note.created, note.body), note) for note in result.notes]
    mended = import_files.put_back(landing.session, existing, keyed, uploads_dir, landing.said)
    landing.files += sum(mended.values())
    return mended


def _write_extra(landing: folder_files.Landing, extra: dict, idmap: dict) -> tuple[int, int]:
    """What comes after the notes it points at. The documents made, and the ones already here."""
    docmap = landing.new["document"]
    docmap.update(extra.get("docmap") or {})
    session, said = landing.session, landing.said
    documents = _write_documents_in(session, extra.get("documents") or [], idmap, said, docmap)
    folder_rest.write(session, extra, idmap, docmap, landing.spaces, said)
    folder_files.write_recordings(landing, extra.get("recordings") or [], idmap)
    folder_files.write_bookmarks(landing, extra.get("bookmarks") or [], idmap, docmap)
    return documents


def _cut_off(session, notes: list, idmap: dict, unpointed: set[int]) -> list:  # noqa: ANN001
    """The notes a cut-off run wrote and never pointed at each other, with their records (`write`'s `unpointed`)."""
    from tessellate.core.database import Entry

    kept = [(idmap.get(note.record.get("id")), note.record) for note in notes]
    return [(session.get(Entry, here), record) for here, record in kept if here in unpointed]


def _halted(progress: Progress) -> bool:
    return progress.stopped is not None and progress.stopped()


def _out_of_the_bin(session, entry, record: dict, binned: set[int], back: list) -> bool:  # noqa: ANN001
    """The note comes back with its reminders, unless it was in the bin in that notebook too."""
    if entry.id not in binned or _binned_there(record):
        return False
    binned.discard(entry.id)
    manager.restore_entry(session, entry)
    _reminders_back(session, entry, record)
    back.append(entry)
    return True


def write(session, result, uploads_dir: Path, progress: Progress | None = None, known: dict | None = None,  # noqa: ANN001
          unpointed: set[int] = frozenset(), update: bool = False) -> dict:
    """Make the notes, boards and documents not already here. Returns the
    counts, the ids made, the old-to-new id map, and lines worth saying.
    `known`: old ids whose notes are here and not in `result` (one thing out of a backup).
    `unpointed`: these notes came from a run that was cut off before its links and boards were
    pointed at them, so the second pass takes them too (`api/import_resume.py`).
    `update`: a page edited in the folder writes its words into the note it came from (its history keeps the old ones)."""
    from tessellate.core.database import Entry

    progress = progress or Progress()
    _categories_in(session, result.extra.get("categories") or [])
    existing, binned = _existing_notes(session, result.notes)
    idmap: dict = dict(known or {})
    made: list = []
    held: list = []
    back: list = []
    said: list[str] = []
    merged = 0
    stopped = False
    spaces: dict = {}
    landing = folder_files.Landing(session, spaces, said)
    edited = _edited_here(existing, result.notes if update else [])
    updated: list[tuple[int, int]] = []
    mended = _write_first(landing, result, existing, uploads_dir)
    for done, note in enumerate(result.notes, 1):
        stopped = _halted(progress)
        if stopped:
            break
        old = note.record.get("id")
        found = existing.get(_fingerprint(note.created, note.body))
        if found is not None:
            idmap[old] = found
            entry = session.get(Entry, found)
            held.append((entry, note.record))
            returned = _out_of_the_bin(session, entry, note.record, binned, back)
            met = _met(session, found, note, edited, updated)
            merged += 0 if returned else met
        else:
            entry = _make_entry(session, note.record, said, spaces)
            idmap[old] = entry.id
            landing.files += import_files.write_files(session, entry, note, uploads_dir)
            made.append((entry, note.record))
            if done % progress.every == 0:
                session.commit()
        _tell(progress, done, len(result.notes))
    earlier = _cut_off(session, result.notes, idmap, unpointed)
    _second_pass(session, earlier + made, idmap, said)
    _held_again(session, held, unpointed, idmap, {entry.id for entry, _ in made})
    documents = (0, 0) if stopped else _write_extra(landing, result.extra, idmap)
    folder_refs.point(landing, earlier + made, result.notes, idmap, same=known is not None)
    session.commit()
    came = back + [entry for entry, _ in made]
    in_library = landing.in_library(result.notes)
    return {"imported": len(came), "already": merged, "ids": [entry.id for entry in came], "entries": came,
            "idmap": idmap, "said": said, "stopped": stopped, "updated": len(updated), "documents": documents[0], "documents_already": documents[1],
            "attachments": landing.files - in_library, "library": in_library, "mended": list(mended),
            "people": [], "places": []}
