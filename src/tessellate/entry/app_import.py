"""Bringing notes in from another app: Notion, Obsidian, Evernote and Apple
Notes (WORLD_CLASS_PLAN H6 and 5.7, row 25).

One reader per app, each turning that app's export into the same plain
record (`Imported`), and one writer (`write`) that makes the notes. The
readers never touch the database and the writer never parses a file, so a
fifth app is one more reader.

**Idempotent by source.** Every note carries a key that names where it came
from, stored in `Entry.source_path` as `<app>:<key>`: Notion's page id,
Evernote's own note fingerprint (title, created time and the start of its
text), the path inside an Obsidian vault or an Apple Notes export. Importing
the same export twice makes nothing the second time; a note whose source
moved on is still the note the person may have edited since, so it is left
alone rather than overwritten, and the summary says how many were already
there. `source_path` is also what `manager.came_from_outside` reads, so an
imported note is text from outside for the agent's injection guard.

**What each export looks like** (checked against the apps' own exports):

- *Notion*, "Markdown & CSV": a zip (sometimes a zip of zips) of
  ``Page Title <32 hex>.md`` files, sub-pages in a folder of the same name,
  links between pages as relative ``.md`` paths. HTML exports are read the
  same way. Database CSVs are the rows' table; their rows are also pages, so
  the CSVs themselves are left out and said so.
- *Obsidian*: a vault, as a zip or as the files themselves with their
  relative paths. YAML front matter gives the category and tags; the
  ``[[wiki links]]`` are kept as written, which this app reads natively.
- *Evernote*: ``.enex``, one XML file per notebook, each ``<note>`` with its
  title, ENML body (XHTML), created time and tags. Parsed with defusedxml
  (no entity expansion, no external fetches); the notebook's file name is
  where its notes file (`Imported.hint`).
- *Apple Notes*: Apple has no bulk export, so this reads what the common
  exporters write: one ``.html``, ``.md`` or ``.txt`` per note in a folder
  per Notes folder. The folder is where its notes file (`Imported.hint`).
"""

from __future__ import annotations

import importlib
from tessellate.core import clock
from tessellate.entry import folder_files, import_files, properties, provenance, vault_import
from tessellate.entry.import_folders import folders_of, kept_folder
import hashlib
import io
import logging
import posixpath
import re
import shutil
import zipfile
from datetime import datetime, time
from typing import Iterable, BinaryIO, Callable
from urllib.parse import unquote
from tessellate.core import deps, zipread
from tessellate.entry.import_types import Imported, ReadResult, _attach, _text, _title_from_body, _with_title  # noqa: F401  (named here too)
from tessellate.entry.keep_import import read_keep
from tessellate.entry.tagnames import inline_tags, normalise_tags
from tessellate.entry.importer import NOTE_SUFFIXES
from tessellate.entry.provenance import APP_LABELS

SOURCES = ("notion", "obsidian", "evernote", "apple", "keep", "memorymap", "readwise", "kindle", "tasks")

#: Per file, and over a whole archive once unpacked: a zip bomb stops here.
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024
MAX_NOTES = 5000
#: Every empty member costs memory too: a small zip of a million filled 400 MB (w-security-1222).
MAX_MEMBERS = 50_000

#: Every pattern here runs on an uploaded file, so none may backtrack
#: quadratically (CodeQL's `py/polynomial-redos`; the final scan measured
#: 2 to 10 s on 20 to 180 KB of the old shapes): a run that could restart at
#: every position is bounded by a character it may not contain (`[^\[\]]`,
#: `[^<>]`), and the Notion id is a fixed-width tail, not a regex.
_NOTION_LINK = re.compile(r"\[([^\[\]]*)\]\(([^()\[\]\s]+?\.(?:md|html))\)")
_HEX = frozenset("0123456789abcdefABCDEF")
_HTML_SUFFIXES = (".html", ".htm")


class TooBig(ValueError):
    pass


# --- files in, files out ------------------------------------------------------


def size_of(data: "bytes | BinaryIO") -> int:
    if isinstance(data, bytes):
        return len(data)
    here = data.tell()
    end = data.seek(0, io.SEEK_END)
    data.seek(here)
    return end


def _bytes(data: "bytes | BinaryIO") -> bytes:
    if isinstance(data, bytes):
        return data
    data.seek(0)
    return data.read()


def _own_handle(data: "bytes | BinaryIO") -> "BinaryIO | str":
    """What the zip is opened from. Its files may be read after `expand` returns, when a staged
    upload has been closed, so such a zip is opened again by its path."""
    if isinstance(data, bytes):
        return io.BytesIO(data)
    name = getattr(data, "name", None)
    return name if isinstance(name, str) else data


def _wanted(info: zipfile.ZipInfo) -> bool:
    """A file, and not one macOS puts beside each it zips."""
    inner = info.filename.replace("\\", "/")
    return not (info.is_dir() or inner.startswith("__MACOSX/") or posixpath.basename(inner).startswith("._"))


def _member(read, archive: zipfile.ZipFile, info: zipfile.ZipInfo, cap: int, skipped: list[str]):  # noqa: ANN001, ANN202
    """One member as `read` hands it back, or None with why it was left out in `skipped`."""
    try:
        return read(archive, info, cap)
    except (zipread.MemberTooLarge, zipread.MemberUnreadable) as exc:
        skipped.append("{}: {}".format(info.filename.replace("\\", "/"), zipread.why_not(info, exc, cap)))
        return None


class _Room:
    """What an import has taken: files counted, bytes held in memory, and bytes that wait on disk."""

    def __init__(self) -> None:
        self.members = self.held = self.waiting = 0

    def count(self, members: int) -> None:
        self.members += members
        if self.members > MAX_MEMBERS:
            raise TooBig(f"That export holds more files than this app will unpack ({MAX_MEMBERS:,}).")

    def hold(self, size: int) -> None:
        self.held += size
        if self.held > MAX_ARCHIVE_BYTES:
            raise TooBig(f"That export is larger than {MAX_ARCHIVE_BYTES // (1024 * 1024)} MB unpacked.")

    def wait(self, size: int) -> None:
        self.waiting += size
        if self.waiting > shutil.disk_usage(deps.get_config().data_dir).free:
            raise TooBig("There is not enough free disk space for the pictures and files in that export.")


def expand(files: list[tuple[str, "bytes | BinaryIO"]], skipped: list[str] | None = None,
           max_file: int = MAX_FILE_BYTES, waits: "Callable[[str], bool] | None" = None,
           zips: int = 2) -> list[tuple[str, "bytes | zipread.Member | zipread.Loose"]]:
    """Every file, with zips (and zips inside zips, `zips` levels in all) opened.

    `waits` names the files a note keeps, which stay where they are until they are written: a notebook
    or a vault full of pictures is held to neither the caps below nor to memory (L-general-4627, 4628).
    A Tessellate folder's own zip is opened and none inside it, which is such a file (L-general-4633).

    Nothing is written to disk: members are read into memory, so a name with
    `..` in it is only a string. The sizes are capped as they are read. A
    file left out is named in `skipped`, with why, for the import report.

    A file may be bytes or a seekable file object (the spooled upload, K34):
    a zip is opened from it and read one member at a time, so the upload is
    never held whole in memory beside its members.
    """
    skipped = [] if skipped is None else skipped
    out: list[tuple[str, bytes]] = []
    room = _Room()
    waits = waits or (lambda _name: False)

    def add(name: str, data: "bytes | BinaryIO", depth: int) -> None:
        if name.lower().endswith(".zip") and depth < zips:
            try:
                archive = zipfile.ZipFile(_own_handle(data))
            except zipread.UNOPENABLE:
                skipped.append(f"{name}: not a zip that can be opened")
                return
            infos = archive.infolist()
            room.count(len(infos))
            for info in filter(_wanted, infos):
                inner = info.filename.replace("\\", "/")
                if waits(inner):
                    room.wait(info.file_size)
                    if (held := _member(zipread.Member, archive, info, folder_files.MAX_FILE_BYTES, skipped)) is not None:
                        out.append((inner.lstrip("/"), held))
                    continue
                #: The declared size, checked before a byte is inflated; a
                #: member that lies about it is cut at it (`core/zipread.py`).
                room.hold(info.file_size)
                if (body := _member(zipread.member_bytes, archive, info, MAX_ARCHIVE_BYTES, skipped)) is not None:
                    add(inner, body, depth + 1)
            return
        if waits(name) and isinstance(getattr(data, "name", None), str):
            room.wait(size_of(data))
            out.append((name.replace("\\", "/").lstrip("/"), zipread.Loose(data.name, size_of(data))))
            return
        if size_of(data) > max_file and not name.lower().endswith(".enex"):
            skipped.append(f"{name}: larger than {max_file // (1024 * 1024)} MB")
            return
        out.append((name.replace("\\", "/").lstrip("/"), _bytes(data)))

    for name, data in files:
        add(name, data, 0)
    return out


def _html_body(html: str) -> str:
    from tessellate.core.docview import html_to_markdown

    return html_to_markdown(html).strip()


# --- Notion -------------------------------------------------------------------


def _notion_name(stem: str) -> tuple[str, str | None]:
    """`("Page Title", "1a2b...")` from `Page Title 1a2b...`."""
    tail = stem[-32:]
    if len(stem) > 32 and stem[-33].isspace() and set(tail) <= _HEX:
        return stem[:-33].strip(), tail.lower()
    return stem.strip(), None


def _notion_links(body: str) -> str:
    """Notion's relative links between pages become `[[wiki links]]`."""

    def swap(match: re.Match) -> str:
        target = unquote(match.group(2))
        if "://" in target:
            return match.group(0)
        stem = posixpath.splitext(posixpath.basename(target))[0]
        title, _ = _notion_name(stem)
        return f"[[{title}]]" if title else match.group(0)

    return _NOTION_LINK.sub(swap, body)


def read_notion(files: list[tuple[str, bytes]]) -> ReadResult:
    result = ReadResult()
    for name, data in files:
        lower = name.lower()
        if lower.endswith(".csv"):
            result.skipped.append(f"{name}: a database table (its rows are imported as pages)")
            continue
        if not lower.endswith(NOTE_SUFFIXES + _HTML_SUFFIXES):
            continue
        text = _text(data)
        if text is None:
            result.skipped.append(f"{name}: not a text file")
            continue
        stem = posixpath.splitext(posixpath.basename(name))[0]
        title, page_id = _notion_name(stem)
        body = _html_body(text) if lower.endswith(_HTML_SUFFIXES) else text
        body = _notion_links(body)
        if not body.strip() and not title:
            result.skipped.append(f"{name}: empty")
            continue
        parent = posixpath.dirname(name)
        category = _notion_name(posixpath.basename(parent))[0] if parent else None
        result.notes.append(
            Imported(
                key=page_id or name,
                title=title,
                body=_with_title(title, body),
                hint=category or None,
                path=name,
            )
        )
    _attach_referenced(result.notes, files)
    return result


# --- Obsidian -----------------------------------------------------------------


def read_obsidian(files: list[tuple[str, bytes]], parse_frontmatter) -> ReadResult:  # noqa: ANN001
    """`parse_frontmatter` is the markdown importer's own (routes_settings),
    passed in so a vault reads exactly as the existing Import markdown reads
    it, front matter properties kept in the text included. The folder this app
    exports, edited in Obsidian and brought back, loses the list of files the
    export put under each note: they are attached."""
    from tessellate.entry import export_folder

    result = ReadResult()
    files = [(name, data) for name, data in files if "/." not in f"/{name}"]  # .obsidian/, .trash/
    files, called = vault_import.without_sidecars(files, export_folder.MANIFEST, export_folder.FORMAT)
    folders = folders_of([name for name, _ in files])
    boards = vault_import.canvases(files, result.skipped)
    for name, data in files:
        if not name.lower().endswith(NOTE_SUFFIXES):
            continue
        text = _text(data)
        if text is None:
            result.skipped.append(f"{name}: not a text file")
            continue
        meta, body = parse_frontmatter(text)
        stem = posixpath.splitext(posixpath.basename(name))[0]
        #: A named page with no words is still a page other notes link to; only an unnamed one says nothing.
        if not body.strip() and vault_import.unnamed(stem):
            result.skipped.append(f"{name}: empty")
            continue
        tags = meta.get("tags") or []
        result.notes.append(
            Imported(
                key=name,
                title=stem,
                body=vault_import.titled(stem, export_folder.strip_attachments(body)),
                tags=list(tags) if isinstance(tags, list) else [str(tags)],
                category=meta.get("category") or None,
                hint=folders.get(name),
                created=meta.get("created"),
                path=name,
                record={"is_private": True} if meta.get("private") else None,
                left_out_of_folders=not folders.get(name) and any(folders.values()),
                as_file=(meta, body),
            )
        )
    result.extra = _vault_rest(files, result.notes, boards) | {"called": called}
    return result


def _vault_rest(files: list[tuple[str, bytes]], notes: list[Imported], boards: list[dict]) -> dict:
    """What `api/vault_whole.py` writes once the notes are in; the files a note names are attached here."""
    used = _attach_referenced(notes, files)
    return {"boards": boards, "loose": _loose(files, used, boards), "files": {name: data for name, data in files if _is_file(name)},
            "pages": [note.key for note in notes]}


def _is_file(name: str) -> bool:
    """A file of the vault that is neither a page nor a canvas."""
    return not name.lower().endswith((*NOTE_SUFFIXES, vault_import.CANVAS))


def _loose(files: list[tuple[str, bytes]], used: set[str], boards: list[dict]) -> list[tuple[str, bytes]]:
    """The files no page and no canvas shows: the Library's, or said in the report (`api/vault_whole.py`)."""
    names = vault_import.index([name for name, _ in files])
    shown = {vault_import.find(shape["words"], names) for board in boards for shape in board["shapes"] if shape["kind"] == "file"}
    return [(name, data) for name, data in files if _is_file(name) and name not in used and name not in shown]


# --- attachments (L-general-716) ------------------------------------------------

_REF = re.compile(r"!?\[\[([^\[\]|#]+)(?:[|#][^\[\]]*)?\]\]|!?\[[^\[\]]*\]\(<?([^()<>\s]+)>?(?:\s+\"[^\"]*\")?\)|\bsrc=\"([^\"]+)\"")


def _targets(text: str) -> list[str]:
    """The file paths a note's text points at: links, images, embeds and `src`, not web or text pages."""
    out = []
    for match in _REF.finditer(text):
        target = unquote(next(g for g in match.groups() if g)).strip()
        if "://" in target or target.startswith("data:") or target.lower().endswith(NOTE_SUFFIXES + _HTML_SUFFIXES):
            continue
        out.append(target)
    return out


def _attach_referenced(notes: list[Imported], files: list[tuple[str, bytes]]) -> set[str]:
    """Every non-text file a note's text points at, found in the same upload. The names of those found.

    Looked up relative to the note, then from the root, then (an Obsidian embed
    names only the file) by its file name."""
    by_path = dict(files)
    by_base: dict[str, str] = {}
    used: set[str] = set()
    for name in by_path:
        if not name.lower().endswith(NOTE_SUFFIXES + _HTML_SUFFIXES + (".enex", ".zip")):
            by_base.setdefault(posixpath.basename(name).lower(), name)
    for note in notes:
        text = _text(by_path.get(note.path) or b"")
        folder = posixpath.dirname(note.path)
        for target in _targets(text or ""):
            beside = posixpath.normpath(posixpath.join(folder, target))
            own = posixpath.join(posixpath.splitext(note.path)[0], target)  # the note's own folder, before another note's file of that name
            found = next((path for path in (beside, target, own) if path in by_path), None) or by_base.get(posixpath.basename(target).lower())
            if found is not None and found != note.path and not found.lower().endswith(vault_import.CANVAS):
                used.add(found)
                _attach(note, posixpath.basename(target), by_path[found])
    return used


# --- Evernote -----------------------------------------------------------------


def _enex_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        # Evernote writes UTC; the notebook stores naive UTC (`utcnow`).
        return datetime.strptime(value.strip(), "%Y%m%dT%H%M%SZ")
    except ValueError:
        return None


def _enml(content: str) -> str:
    """An ENML body as markdown: `en-media` (an attached file the export
    carries as base64 elsewhere) and the to-do tag become words, the rest is
    XHTML."""
    content = re.sub(r"<\?xml[^<>]*\?>|<!DOCTYPE[^<>]*>", "", content or "")
    content = re.sub(r"<en-todo\s+checked=\"true\"\s*/>", '<input type="checkbox" checked>', content)
    content = re.sub(r"<en-todo[^<>]*/>", '<input type="checkbox">', content)
    #: An `en-media` element is empty in ENML, so its opening tag is the
    #: attachment and a closing tag is dropped; matching open-to-close with a
    #: lazy `.*?` scanned to the end of the file once per unclosed tag.
    content = re.sub(r"<en-media[^<>]*>", " [attachment] ", content)
    content = content.replace("</en-media>", "")
    content = content.replace("<en-note", "<div").replace("</en-note>", "</div>")
    return _html_body(content)


def _resources(note) -> list[tuple[str, bytes]]:  # noqa: ANN001
    """`[(file name, bytes)]` for a note's `<resource>` elements. One that is not valid
    base64, empty or over the file cap is left out."""
    import base64
    import binascii

    out: list[tuple[str, bytes]] = []
    for number, resource in enumerate(note.findall("resource"), 1):
        raw = "".join((resource.findtext("data") or "").split())
        try:
            data = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError):
            continue
        if not data or len(data) > MAX_FILE_BYTES:
            continue
        name = (resource.findtext("resource-attributes/file-name") or "").strip()
        if not name:
            mime = (resource.findtext("mime") or "").split("/")[-1].split("+")[0]
            name = f"attachment {number}" + (f".{mime}" if mime.isalnum() else "")
        out.append((posixpath.basename(name), data))
    return out


def _evernote_note(name: str, notebook: str, note) -> Imported | None:  # noqa: ANN001
    """One `<note>` as an `Imported` with its resources attached, or None when it is empty."""
    title = (note.findtext("title") or "").strip()
    created = note.findtext("created")
    body = _enml(note.findtext("content") or "")
    if not body and not title:
        return None
    fingerprint = hashlib.sha1(f"{title}\n{created}\n{body[:200]}".encode("utf-8")).hexdigest()[:20]
    kept = Imported(
        key=fingerprint,
        title=title,
        body=_with_title(title, body),
        tags=[t.text.strip() for t in note.findall("tag") if t.text and t.text.strip()],
        hint=notebook or None,
        created=_enex_time(created),
        path=f"{name}#{title[:80]}",
    )
    for file_name, data in _resources(note):
        _attach(kept, file_name, data)
    return kept


def read_evernote(files: list[tuple[str, bytes]]) -> ReadResult:
    from defusedxml import ElementTree

    result = ReadResult()
    for name, data in files:
        if not name.lower().endswith(".enex"):
            continue
        try:
            root = ElementTree.fromstring(data)
        except Exception:  # noqa: BLE001  # defusedxml refuses entities by raising
            logging.getLogger(__name__).debug("read_evernote: defusedxml refuses entities by raising", exc_info=True)
            result.skipped.append(f"{name}: not a readable Evernote export")
            continue
        notebook = posixpath.splitext(posixpath.basename(name))[0]
        for note in root.iter("note"):
            kept = _evernote_note(name, notebook, note)
            if kept is None:
                result.skipped.append(f"{name}: an empty note")
            else:
                result.notes.append(kept)
    return result


# --- Apple Notes --------------------------------------------------------------


def read_apple(files: list[tuple[str, bytes]]) -> ReadResult:
    result = ReadResult()
    folders = folders_of([name for name, _ in files])
    for name, data in files:
        lower = name.lower()
        if not lower.endswith(NOTE_SUFFIXES + _HTML_SUFFIXES):
            continue
        text = _text(data)
        if text is None:
            result.skipped.append(f"{name}: not a text file")
            continue
        body = _html_body(text) if lower.endswith(_HTML_SUFFIXES) else text.strip()
        if not body:
            result.skipped.append(f"{name}: empty")
            continue
        title = posixpath.splitext(posixpath.basename(name))[0].strip() or _title_from_body(body)
        folder = folders.get(name) or posixpath.basename(posixpath.dirname(name))
        result.notes.append(Imported(key=name, title=title, body=_with_title(title, body), hint=folder or None, path=name))
    _attach_referenced(result.notes, files)
    return result


def own_source(source: str, files: "Iterable[tuple[str, bytes | BinaryIO]]") -> str:
    """The reader for what was picked: the folder this notebook exports is a vault to another app and still itself
    under From Obsidian (L-general-10203). Asked before the files are read, because which of them wait on disk, and
    how large they may be, follow the answer. Reads the manifest only, and leaves it where it found it."""
    return "memorymap" if source == "obsidian" and _ours(files) else source


def _ours(files: "Iterable[tuple[str, bytes | BinaryIO]]") -> bool:
    """Whether what was picked, loose or zipped, holds this notebook's own manifest."""
    from tessellate.entry import export_folder

    for name, data in files:
        lower = name.lower()
        if posixpath.basename(lower) != export_folder.MANIFEST and not lower.endswith(".zip"):
            continue
        spool = io.BytesIO(data) if isinstance(data, bytes) else data
        try:
            if export_folder.ours(_manifests(spool) if lower.endswith(".zip") else [(name, spool.read())]):
                return True
        except (zipfile.BadZipFile, OSError, RuntimeError):
            continue
        finally:
            spool.seek(0)
    return False


def _manifests(spool: BinaryIO) -> list[tuple[str, bytes]]:
    """The manifests in a zip, read from its index: a vault of pictures is not read into memory to be told apart."""
    from tessellate.entry import export_folder

    with zipfile.ZipFile(spool) as archive:
        return [(m, archive.read(m)) for m in archive.namelist() if posixpath.basename(m) == export_folder.MANIFEST]


def read(source: str, files: list[tuple[str, "bytes | BinaryIO"]], parse_frontmatter=None) -> ReadResult:  # noqa: ANN001
    if source not in SOURCES:
        raise ValueError(source)
    skipped: list[str] = []
    result = _read_expanded(source, expand(files, skipped, _max_file(source), _waits(source), zips=1 if source == "memorymap" else 2), parse_frontmatter)
    result.skipped[:0] = skipped
    if len(result.notes) > MAX_NOTES:
        result.skipped.append(f"{len(result.notes) - MAX_NOTES} more notes past the {MAX_NOTES} one import takes")
        result.notes = result.notes[:MAX_NOTES]
    if source not in ("memorymap", "tasks"):  # those two bring their own
        _dated_tasks(result.notes)
    return result


def _dated_tasks(notes: list[Imported]) -> None:
    """Each note's dated tasks as the reminders they make here (`task_dates`), and one line for those gone by."""
    from tessellate.core.config import user_now
    from tessellate.entry import task_dates

    now = user_now(importlib.import_module("tessellate.core.deps").get_config())
    for private in (False, True):  # a private note's tasks are counted, never written down: the report is a plain file
        late = []
        for note in notes:
            if bool((note.record or {}).get("is_private")) == private:
                note.due, gone = task_dates.reminders(note.body, now)
                late += [(note, words) for words in gone]
        if late:
            late[0][0].said.append(_gone_by([words for _, words in late], private))


def _gone_by(words: list[str], private: bool) -> str:
    one = len(words) == 1
    more = f" and {len(words) - 5:,} more" if len(words) > 5 else ""
    named = f" in {'a private note' if one else 'private notes'}" if private else f": {', '.join(words[:5])}{more}"
    return (f"{len(words):,} open {'task was' if one else 'tasks were'} due on a day gone by, so "
            f"{'it has' if one else 'they have'} no reminder{named}")


#: Read whole by the readers of a vault or a folder of notes; every other file there is one a note keeps.
_READ_WHOLE = NOTE_SUFFIXES + _HTML_SUFFIXES + (".csv", ".zip", vault_import.CANVAS)
#: The exports whose files wait on disk: the rest are one file read whole.
WAIT_ON_DISK = ("memorymap", "notion", "obsidian", "apple", "keep")


def _waits(source: str) -> "Callable[[str], bool] | None":
    if source == "memorymap":
        return folder_files.lazy
    if source == "keep":
        return lambda name: not name.lower().endswith((".json", ".zip"))
    return (lambda name: not name.lower().endswith(_READ_WHOLE)) if source in WAIT_ON_DISK else None


def _max_file(source: str) -> int:
    from tessellate.entry import export_folder

    return export_folder.MAX_ATTACHMENT_BYTES if source == "memorymap" else MAX_FILE_BYTES


def _read_expanded(source: str, expanded: list[tuple[str, bytes]], parse_frontmatter) -> ReadResult:  # noqa: ANN001
    if source == "memorymap":
        from tessellate.entry import export_folder

        notes, skipped, extra = export_folder.read(expanded, parse_frontmatter)
        return ReadResult(notes=[Imported(**note) for note in notes], skipped=skipped, extra=extra)
    if source == "notion":
        result = read_notion(expanded)
    elif source == "obsidian":
        result = read_obsidian(expanded, parse_frontmatter)
    elif source == "evernote":
        result = read_evernote(expanded)
    elif source in ("readwise", "kindle"):
        highlight_import = importlib.import_module("tessellate.entry.highlight_import")  # it imports this module

        result = (highlight_import.read_readwise if source == "readwise" else highlight_import.read_kindle)(expanded)
    elif source == "keep":
        result = read_keep(expanded)
    elif source == "tasks":
        from tessellate.core.config import user_now

        #: By name: both import this package, and a cycle is refused (see `highlight_import` above).
        task_import = importlib.import_module("tessellate.entry.task_import")
        result = task_import.read(expanded, user_now(importlib.import_module("tessellate.core.deps").get_config()))
    else:
        result = read_apple(expanded)
    return result


# --- the day a note was written (CHAT_PLAN section 2, the import row) -------------

#: The property lines an export writes the day under: Obsidian's `date:` and
#: `created:`, Notion's "Created:" and "Created time:", a hand-made "Written:".
_WRITTEN_KEYS = re.compile(r"^[^\S\n]*(?:created(?: time| at| on)?|date(?: created)?|written(?: on)?)\s*:\s*(.+?(?<!\s))\s*$", re.I | re.M)
_YEAR = re.compile(r"\b\d{4}\b")


def _absolute_day(text: str) -> datetime | None:
    """The first day in `text` said with its year, read by the one
    recogniser (decision 46): "2024-03-14", "March 14, 2024 9:41 AM",
    "14 March 2024". A day said without a year ("friday", "tomorrow") is
    relative to a moment the export does not record, so it is not read."""
    from tessellate.ai import recognise

    for span in recognise.recognise(text, now=clock.utc()):
        if span.rank or span.kind not in ("date", "datetime") or not _YEAR.search(span.text):
            continue
        value = span.value
        if isinstance(value, datetime):
            return clock.naive_utc(value)
        #: Midday, so the day stays the day in every zone the timeline is read in.
        return datetime.combine(value, time(12))
    return None


def written_on(title: str, body: str) -> datetime | None:
    """The day a note says it was written: a `created:` or `date:` line in
    its first lines, else its title (a daily note named "2024-03-14"). None
    when neither names a day with its year."""
    head = "\n".join((body or "").split("\n")[:12])
    for found in _WRITTEN_KEYS.finditer(head):
        day = _absolute_day(found.group(1))
        if day is not None:
            return day
    return _absolute_day(title or "")


def people_and_places(body: str) -> dict:
    """The people and places a note names, as the recogniser reads them, for
    the import's summary."""
    from tessellate.ai import recognise

    found: dict[str, set[str]] = {"person": set(), "place": set()}
    for span in recognise.recognise((body or "")[:20000], now=clock.utc()):
        if span.kind in found and not span.rank:
            found[span.kind].add(span.text)
    return {"people": sorted(found["person"]), "places": sorted(found["place"])}


# --- the writer ---------------------------------------------------------------


def source_key(source: str, key: str) -> str:
    """What `Entry.source_path` holds for an imported note: the app and its key."""
    return f"{source}:{key}"[:500]


def _already_here(session, keys: list[str]) -> dict[str, int]:  # noqa: ANN001
    """The keys of the notes already here, each with its note's id."""
    from sqlalchemy import select

    from tessellate.core.database import Entry

    existing: dict[str, int] = {}
    live = select(Entry.source_path, Entry.id).where(Entry.is_deleted.is_(False))
    for at in range(0, len(keys), 500):
        existing.update(session.execute(live.where(Entry.source_path.in_(keys[at : at + 500]))).all())
    #: A sealed note remembers a digest of its key, not the key (`provenance.sealed_path`).
    hidden = {provenance.hidden_path(key): key for key in keys}
    for stored, entry_id in session.execute(live.where(Entry.source_path.contains(provenance.SEALED_PATH, autoescape=True))):
        if (key := hidden.get(provenance.path_key(stored))) is not None:
            existing[key] = entry_id
    return existing


#: Most people, and most places, a note gets as tags from what it names.
NAME_TAGS_PER_KIND = 3


def name_tags(names: dict) -> list[str]:
    """The people and places a note names, as the tags it is written with (L575):
    the names as written, a few of each so a note that lists a whole team is not
    one tag per member."""
    return [*names["people"][:NAME_TAGS_PER_KIND], *names["places"][:NAME_TAGS_PER_KIND]]


def sealed_space(session) -> bool:  # noqa: ANN001
    from tessellate.entry import private_space

    return private_space.is_private_space(session, session.info.get("workspace_id"))


def folder_hint(source_path: str | None) -> str:
    """The folder an Obsidian note sat in (`obsidian:vault/Golf/Bunker.md` -> "Golf"), as
    words for the filer's name vote; "" at the vault's top and for any other source (the
    first folder is the vault's own name, not a category)."""
    app, _, path = (source_path or "").partition(":")
    parts = path.split("/")
    return parts[-2] if app == "obsidian" and len(parts) >= 3 else ""


#: How sure a filing by the source's folder is said to be: as a thread's (75), under a choice (100).
SOURCE_CONFIDENCE = 75
def kept_under(note: Imported) -> str:
    """`kept_folder` of where a note says it was kept."""
    return kept_folder(note.hint)


def source_why(source_path: str | None, category: str) -> str:
    """The reason said for a note filed by its folder in the app it came from."""
    label = APP_LABELS.get((source_path or "").partition(":")[0])
    return f"It was kept under “{category}” in {label}." if label else ""


def _scrub_if_sealed(session, made: list) -> None:  # noqa: ANN001
    from tessellate.entry import manager_private

    if any(entry.is_private for entry in made):
        manager_private.scrub_private_leftovers(session)


def _filed(session, entry, note: Imported, kept: str) -> None:  # noqa: ANN001
    """How the new note's category was come by, or that it still waits for one."""
    from tessellate.entry import manager

    if note.category:
        entry.user_filed = True  # the note itself said where it belongs (front matter, a sidecar)
    elif kept:
        #: L-general-803: filed where it was kept, and said so; not the person's
        #: choice here, so a move by hand is a correction like any other.
        entry.filing_state = manager.WORDS_FILED
    elif not note.left_out_of_folders and not sealed_space(session):
        #: L-general-612: no category from the app, so the filer settles it in the
        #: background (`routes_import` queues it). A private space's note is never
        #: sent to the filer (as `capture._filing_for`).
        entry.filing_state = "pending"


def _make(session, note: Imported, key: str, names: dict | None = None):  # noqa: ANN001, ANN202
    from tessellate.entry import manager, manager_private

    kept = "" if note.category else kept_under(note)
    entry = manager.create_entry(
        session,
        note.body,
        category_name=note.category or kept or manager.UNCATEGORISED,
        tags=normalise_tags([*note.tags, *inline_tags(note.body), *name_tags(names or {"people": [], "places": []})]),
        ai_confidence=100 if note.category else SOURCE_CONFIDENCE if kept else 0,
        commit=False,
        dates=False,
    )
    entry.source_path = key
    _filed(session, entry, note, kept)
    created = note.created or written_on(note.title, note.body)
    if created is not None:
        entry.created_at = created
    #: "Tomorrow" in a note from 2024 meant a day in 2024: the dated mentions
    #: are read once, on the day the note was written (`dates=False` above).
    manager.record_dates(session, entry)
    record = note.record or {}
    entry.pinned, entry.colour = bool(record.get("pinned")), record.get("colour")
    if record.get("archived"):
        entry.archived_at = clock.naive_utc(clock.utc())
    if record.get("is_private"):
        manager_private.set_private(session, entry, True)  # sealed before the first commit
    return entry


#: The most rows one preview lists: a vault can hold tens of thousands, and a
#: list nobody can scroll is not a preview. Notes past it still import.
PREVIEW_LIMIT = 1000


def preview(session, source: str, notes: list[Imported], limit: int = PREVIEW_LIMIT, plain: frozenset = frozenset()) -> dict:  # noqa: ANN001
    """What a run would make, without making it (INBOX 1520, S36): a row per
    note with its title, the first words, where it came from and whether it is
    already here, so the person can untick before anything is written."""
    shown = notes[:limit]
    if source == "memorymap":
        from tessellate.entry import export_folder

        mine, edited = export_folder.here(session, notes)
        existing = {source_key(source, key): at for key, at in mine.items()}
    else:
        existing, edited = _already_here(session, [source_key(source, n.key) for n in notes]), set()
    lost = import_files.missing(session, {existing[key]: note for note in shown if (key := source_key(source, note.key)) in existing})
    rows = []
    for note in shown:
        here = existing.get(source_key(source, note.key))
        body = properties.strip(note.body).strip()
        first, _, rest = body.partition("\n")
        words = rest if first.strip().lstrip("#").strip().casefold() == note.title.casefold() else body
        rows.append({
            "key": note.key,
            "title": note.title or "Untitled",
            "snippet": note.snippet or words.strip(),  # whole: the route clips it
            "path": note.path,
            "tags": normalise_tags([*note.tags, *inline_tags(note.body)])[:5],
            "folder": "" if note.category else kept_under(note),
            "already": here is not None or note.key in plain,
            "edited": note.key in edited and here is None,
            "files": len(note.files),
            "missing": len(lost.get(here, ())),
        })
    #: Past the rows, the ones already here: the run skips them, so the sheet must not count them as coming.
    more_here = sum(source_key(source, note.key) in existing or note.key in plain for note in notes[limit:])
    return {"notes": rows, "more": max(0, len(notes) - len(shown)), "more_here": more_here}


def _tell(progress, done: int, total: int) -> None:  # noqa: ANN001
    if progress.step is not None and done % progress.every == 0:
        progress.step(done, total)


def write(session, source: str, notes: list[Imported], progress=None, uploads_dir=None, kept_as: str = "", plain: frozenset = frozenset()) -> dict:  # noqa: ANN001
    """Make the notes that are not already here. Returns the counts and ids.

    `plain` (`dir_import.by_markdown`): keys already notes by another route.

    `progress` (`export_folder.Progress`) is told every hundred notes and
    asked before each one whether to stop; every hundred notes are
    committed (and the rest at the end or on a stop), so a stop keeps what was written."""
    from tessellate.entry import export_folder, import_bin, manager, private_tags

    progress = progress or export_folder.Progress()
    #: A dropped file is kept as "dropped:<name>", so its chip names the file, not the reader (L-general-4662).
    keys = [source_key(kept_as or source, n.key) for n in notes]
    existing = _already_here(session, keys)
    ids: list[int] = []
    made: list = []
    seen: set[str] = set()
    already = 0
    named: dict[str, set[str]] = {"people": set(), "places": set()}
    stopped = False
    said: list[str] = []
    mended = import_files.put_back(session, existing, zip(keys, notes), uploads_dir, said)
    attached = sum(mended.values())
    reminders: list[int] = []
    waiting, back = import_bin.Waiting(session), []
    with private_tags.forgetting_once(session):  # one look for shared tags, however many are private
        for done, (note, key) in enumerate(zip(notes, keys), 1):
            stopped = progress.stopped is not None and progress.stopped()
            if stopped:
                break
            _tell(progress, done, len(notes))
            if key in existing or key in seen or note.key in plain:
                already += 1
                continue
            seen.add(key)
            names = people_and_places(note.body)
            binned = waiting.note(key, note.body, private=bool((note.record or {}).get("is_private")))
            if binned is not None:
                manager.restore_entry(session, binned, alone=False)
                back.append(binned)
            entry = binned or _make(session, note, key, names)
            files, due = import_files.beside(session, entry, note, uploads_dir, back=binned is not None)
            attached += files
            reminders += due
            said += note.said
            for kind, found in names.items():
                named[kind].update(found)
            ids.append(entry.id)
            made.append(entry)
            if done % progress.every == 0:
                session.commit()  # in batches, not one fsync per note
    session.flush()
    import_bin.read_again(session, back)
    session.commit()
    _scrub_if_sealed(session, made)
    return {"imported": len(ids), "already": already, "ids": ids, "entries": made, "stopped": stopped,
            "attachments": attached, "mended": list(mended), "reminders": reminders, "said": said, "people": sorted(named["people"])[:50], "places": sorted(named["places"])[:50]}
