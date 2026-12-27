"""Turning an uploaded document into markdown, via markitdown (§37G).

Optional, like `ai/voice.py`'s Whisper: without the package installed, the
route this backs reports "not available" with the install hint rather than
failing in a way that looks broken. `core/extras.py`'s `documents` extra is
what makes it installable from inside the app.
"""

from __future__ import annotations

import threading
import importlib.util
import json
import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, NamedTuple

from tessellate.core import parse_guard, textdecode, zipread
from tessellate.entry import manager_text, properties, vault_import
from tessellate.entry.import_folders import folders_of, kept_folder

INSTALL_HINT = (
    "Importing documents needs a package that isn't installed yet. Install "
    "“Import documents” in Settings, Packages, then restart the app."
)

#: Splits on a top-level markdown heading, the shape a converted PDF/slide
#: deck comes back in when it has real structure (chapters, one heading per
#: slide). `re.MULTILINE` so `^` matches the start of each line, not just the
#: start of the whole document.
_H1 = re.compile(r"^# .+$", re.MULTILINE)


#: One import of files writes at a time, whichever route took them: two posts of the same files would each find
#: nothing already here.
WRITING = threading.Lock()

def markitdown_available() -> bool:
    return importlib.util.find_spec("markitdown") is not None


#: Plain text needs no converter (L-general-613): read as UTF-8 so a .txt, .md
#: or .csv imports with the add-on absent.
PLAIN_SUFFIXES = (".txt", ".md", ".markdown", ".csv")


def can_read(name: str | None) -> bool:
    """Whether a file of this name can be read here: plain text always, anything else with the add-on."""
    return markitdown_available() or is_plain_text(name)


def is_plain_text(name: str | None) -> bool:
    return Path(name or "").suffix.lower() in PLAIN_SUFFIXES


@parse_guard.isolated("document", timeout=180)
def convert_to_markdown(path: Path) -> str:
    """The file's text, as markdown. Raises RuntimeError with the install
    hint when markitdown isn't available, and `parse_guard.ParseStopped`
    when the file hung, crashed or overfilled the reader's child process
    (L-world-class-321)."""
    if path.suffix.lower() in PLAIN_SUFFIXES:
        return textdecode.decode(path.read_bytes())[0].strip()
    if not markitdown_available():
        raise RuntimeError(INSTALL_HINT)
    from markitdown import MarkItDown  # imported only when present

    result = MarkItDown().convert(str(path))
    return (result.text_content or "").strip()


def split_into_sections(text: str) -> list[str]:
    """One note per top-level heading, when there is more than one, a slide
    deck or a document with real chapters is more useful as several notes
    than one long one. A single heading, or none, stays as one note: a
    converter that emits "# Page 1", "# Page 2" for a plain letter would
    otherwise turn one page into several near-empty notes.
    """
    text = text.strip()
    if not text:
        return []
    matches = list(_H1.finditer(text))
    if len(matches) < 2:
        return [text]
    sections = [text[: matches[0].start()].strip()]  # anything before the first heading
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections.append(text[match.start() : end].strip())
    return [section for section in sections if section]


def read_markdown_upload(file, limit: int) -> tuple[str, str, str]:  # noqa: ANN001  # a Starlette UploadFile
    """(name, text, why it is refused): a file over `limit` bytes and one that is not text, holding a NUL
    (binary; a note's text refuses it, `schemas.not_blank`: L-general-1120) are passed over."""
    raw = file.file.read(limit + 1)
    name = file.filename or "note.md"
    if len(raw) > limit:
        return name, "", "larger than 1 MB"
    text = textdecode.decode(raw)[0]
    if "\x00" in text:
        return name, "", "not a text file"
    from tessellate.entry.schemas import MAX_NOTE_CONTENT  # lazy: api imports this module

    # A note over the cap could be made here but never saved again (422 on every edit; deep audit N-2).
    if len(text) > MAX_NOTE_CONTENT:
        return name, "", f"longer than {MAX_NOTE_CONTENT:,} characters"
    return name, text, ""


#: Notes one zip of files may hold: `app_import.MAX_NOTES`, what an import from another app takes.
MAX_ZIP_NOTES = 5000
NOTE_SUFFIXES = (".md", ".markdown", ".txt")


class TooManyNotes(ValueError):
    """More notes in the zips than one import takes; nothing was read."""

    def __init__(self, count: int) -> None:
        super().__init__(too_many(count))
        self.count = count


def too_many(count: int) -> str:
    return f"{count:,} notes in a zip is more than one import handles ({MAX_ZIP_NOTES:,} max): split it into smaller zips."


@dataclass
class _Member:
    """One file of a zip in the shape `read_markdown_upload` reads."""

    filename: str
    file: BinaryIO


def _opened_zips(files: list) -> dict[int, zipfile.ZipFile | None]:
    """Each upload that is a .zip, by its place; None for one that cannot be opened."""
    out: dict[int, zipfile.ZipFile | None] = {}
    for at, upload in enumerate(files):
        if (upload.filename or "").lower().endswith(".zip"):
            try:
                out[at] = zipfile.ZipFile(upload.file)
            except (*zipread.UNOPENABLE, OSError):
                out[at] = None
    return out


def _is_junk(name: str) -> bool:
    return name.endswith("/") or name.startswith("__MACOSX/") or name.rsplit("/", 1)[-1].startswith("._")


def _members(archive: zipfile.ZipFile) -> tuple[list[zipfile.ZipInfo], int]:
    """(the files in it that may be notes, how many others it holds)."""
    real = [info for info in archive.infolist() if not _is_junk(info.filename.replace("\\", "/"))]
    notes = [info for info in real if info.filename.lower().endswith(NOTE_SUFFIXES)]
    return notes, len(real) - len(notes)


def is_vault(files: list) -> bool:
    """A zip that is a vault (a canvas, `.obsidian/`, an attachments folder): read as one, so its boards and files come
    in with the notes. A stray file among loose markdown does not make it one. (The route asks about our own export.)"""
    for archive in _opened_zips(files).values():
        names = [f"/{name.lower()}" for name in archive.namelist()] if archive is not None else []
        if any(name.endswith(vault_import.CANVAS) or "/.obsidian/" in name or "/attachments/" in name for name in names):
            return True
    return False


def _read_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> tuple[str, str, str]:
    """`read_markdown_upload` for one file in a zip. Read up to `limit` whatever size the zip says it is, so a small
    zip that unpacks to a huge file stops there; its name is only ever a string (`cleantext.import_path`)."""
    name = info.filename.replace("\\", "/")
    if info.flag_bits & 1:
        return name, "", "locked with a password; unpack the zip first"
    if info.file_size > limit:
        return name, "", "larger than 1 MB"
    try:
        with archive.open(info) as member:
            return read_markdown_upload(_Member(name, member), limit)
    except (*zipread.UNREADABLE, OSError):
        return name, "", "damaged in the zip"


class NoteFile(NamedTuple):
    """One uploaded file, or one in an uploaded zip. `key` names the second kind for the preview's ticks."""

    name: str
    text: str
    refusal: str
    key: str = ""


def how_many(files: list, left_out: set[str] = frozenset()) -> int:
    """How many `markdown_files` will read, for a progress line: each loose file, and the notes ticked in each zip."""
    zips = _opened_zips(files)
    ticked = (
        f"{files[at].filename}//{info.filename}" not in left_out
        for at, archive in zips.items() if archive is not None for info in _members(archive)[0]
    )
    return len(files) - len(zips) + sum(ticked)


def folders(files: list) -> dict[str, str]:
    """The folders each uploaded note sat in, by its name (`folders_of`): the categories it is kept under."""
    zips = _opened_zips(files)
    names = [str(upload.filename or "") for at, upload in enumerate(files) if at not in zips]
    found = folders_of(names)
    for archive in zips.values():
        found |= folders_of([info.filename for info in _members(archive)[0]]) if archive is not None else {}
    return found


def markdown_files(files: list, limit: int, left_out: set[str] = frozenset()) -> Iterator[NoteFile]:
    """Every uploaded file, a .zip opened into the notes in it: the app's own Markdown export, or a vault zipped up
    (audit a1). `left_out` holds the keys unticked in the preview. One file in memory at a time."""
    zips = _opened_zips(files)
    held = {at: _members(archive) for at, archive in zips.items() if archive is not None}
    count = sum(len(notes) for notes, _ in held.values())
    if count > MAX_ZIP_NOTES:
        raise TooManyNotes(count)
    for at, upload in enumerate(files):
        if at not in zips:
            yield NoteFile(*read_markdown_upload(upload, limit))
            continue
        archive = zips[at]
        if archive is None:
            yield NoteFile(upload.filename, "", "not a zip that can be opened")
            continue
        notes, others = held[at]
        for info in notes:
            key = f"{upload.filename}//{info.filename}"
            if key not in left_out:
                yield NoteFile(*_read_member(archive, info, limit), key)
        if others:
            words = "1 file in it that is not a note" if others == 1 else f"{others} files in it that are not notes"
            yield NoteFile(upload.filename, "", words)


#: Rows the preview lists; the rest come too (`app_import.PREVIEW_LIMIT`).
PREVIEW_ROWS = 1000


def preview_row(key: str, name: str, body: str, already: bool, folder: str = "") -> dict:
    """One note as the import preview draws it: named by its first heading, else by its file, else (this app's export
    names a file `<id>-<its words>`) as the note is named in a list. Its words come whole: the route clips them."""
    #: As the note will read: a `title:` in the block is its heading, and the block itself is not its words.
    body = properties.split(properties.lift_title(body))[1]
    first, _, rest = body.strip().partition("\n")
    title, words = Path(name).stem, body
    if first.startswith("#") and first.lstrip("#").strip():
        title, words = first.lstrip("#").strip(), rest
    elif re.match(r"\d+-", title):
        title = manager_text.display_title(body)
        words = rest if title == first.strip() else body
    return {"key": key, "title": title, "snippet": words.strip(), "already": already, "folder": kept_folder(folder)}


def unticked(text: str) -> set[str]:
    """The keys the preview's person unticked: a JSON list, refused whole (`ValueError`) when it is anything else,
    before a byte is read or written."""
    keys = json.loads(text) if text else []
    if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
        raise ValueError("not a list of keys")
    return set(keys)
