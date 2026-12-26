"""Google Keep's notes in, from Google Takeout: a zip with a `.json` a note and its pictures beside it.

Each note is keyed by the moment it was made, to the microsecond, which Keep never changes: a later
Takeout adds the new notes and leaves the ones here as they are. A label is a tag, a list is a list of
tasks, and a note that was pinned, archived or coloured there is so here. What was in Keep's bin is
left out, and said."""

from __future__ import annotations

import hashlib
import json
import posixpath
from datetime import datetime, timezone

from tessellate.core.html_markdown import safe_address
from tessellate.entry.import_types import Imported, ReadResult, _attach, _text, _title_from_body, _with_title

#: Keep's colours as the swatches here; its brown and grey have no near one.
_COLOURS = {
    "RED": "red", "ORANGE": "orange", "YELLOW": "amber", "GREEN": "green", "TEAL": "teal", "BLUE": "cyan",
    "CERULEAN": "blue", "PURPLE": "violet", "PINK": "pink",
}


def _words(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _rows(note: dict, field: str) -> list[dict]:
    value = note.get(field)
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _when(usec: object) -> datetime | None:
    if not isinstance(usec, int) or usec <= 0:
        return None
    try:
        return datetime.fromtimestamp(usec / 1_000_000, timezone.utc).replace(tzinfo=None)
    except (OverflowError, OSError, ValueError):
        return None


def _is_note(value: object) -> bool:
    """A note of Keep's: a Takeout holds other products' files too."""
    return isinstance(value, dict) and "isTrashed" in value and bool({"title", "textContent", "listContent", "attachments"} & set(value))


def _links(note: dict, text: str) -> list[str]:
    """The pages Keep shows under a note, but not one its words already have."""
    out = []
    for row in _rows(note, "annotations"):
        url = _words(row.get("url"))
        if url.lower().startswith(("https://", "http://")) and url not in text and " " not in url:
            title = " ".join(_words(row.get("title")).replace("[", "(").replace("]", ")").split())
            out.append(f"[{title or url}]({safe_address(url)})")
    return out


def _body(note: dict) -> str:
    text = _words(note.get("textContent"))
    tasks = [
        f"- [{'x' if row.get('isChecked') is True else ' '}] {' '.join(_words(row.get('text')).split())}"
        for row in _rows(note, "listContent") if _words(row.get("text"))
    ]
    return "\n\n".join(filter(None, [text, "\n".join(tasks), *_links(note, text)]))


def _pictures(note: dict, folder: str, by_path: dict, by_stem: dict) -> list[tuple[str, object]]:
    """The files beside a note. Takeout names a `.jpg` as `.jpeg` in the note, so the name without its end is asked for too."""
    out = []
    for row in _rows(note, "attachments"):
        path = posixpath.normpath(posixpath.join(folder, _words(row.get("filePath")) or "."))
        name = path if path in by_path else by_stem.get(posixpath.splitext(path)[0], "")
        if name:
            out.append((posixpath.basename(name), by_path[name]))
    return out


def _fingerprint(title: str, body: str, pictures: list[tuple[str, object]]) -> str:
    """A note Takeout gave no time: known by all that is in it, so two photographs without a word are two notes."""
    said = hashlib.sha1(f"{title}\n{body}".encode())
    for name, picture in pictures:
        said.update(f"\n{name}".encode() + (picture if isinstance(picture, bytes) else b""))
    return said.hexdigest()[:20]


def _imported(name: str, note: dict, beside: dict, by_stem: dict) -> Imported | None:
    """One of Keep's notes with its pictures attached, or None when there is nothing in it."""
    title, body = " ".join(_words(note.get("title")).split()), _body(note)
    pictures = _pictures(note, posixpath.dirname(name), beside, by_stem)
    if not (title or body or pictures):
        return None
    called = title or _title_from_body(body) or posixpath.splitext(posixpath.basename(name))[0]
    made = _when(note.get("createdTimestampUsec"))
    kept = Imported(
        key=str(note["createdTimestampUsec"]) if made else _fingerprint(title, body, pictures),
        title=called,
        body=_with_title(title, body) or f"# {called}",
        tags=list(filter(None, (_words(row.get("name")) for row in _rows(note, "labels")))),
        created=made,
        path=name,
        record={"pinned": note.get("isPinned") is True, "archived": note.get("isArchived") is True,
                "colour": _COLOURS.get(_words(note.get("color")))},
    )
    for file_name, picture in pictures:
        _attach(kept, file_name, picture)
    return kept


def read_keep(files: list[tuple[str, bytes]]) -> ReadResult:
    result, taken = ReadResult(), set()
    beside = {name: data for name, data in files if not name.lower().endswith((".json", ".html", ".txt"))}
    by_stem = {posixpath.splitext(name)[0]: name for name in beside}
    for name, data in files:
        if not name.lower().endswith(".json"):
            continue
        try:
            note = json.loads(_text(data) or "")
        except (ValueError, RecursionError):
            result.skipped.append(f"{name}: not a file that can be read")
            continue
        if not _is_note(note):
            continue
        if note.get("isTrashed") is True:
            called = _words(note.get("title")) or posixpath.splitext(posixpath.basename(name))[0]
            result.skipped.append(f"{called}: in Google Keep’s bin")
        elif kept := _imported(name, note, beside, by_stem):
            if kept.key in taken:  # two notes stamped with one moment are still two
                kept.key += f"-{_fingerprint(kept.title, kept.body, list(kept.files.items()))[:8]}"
            taken.add(kept.key)
            result.notes.append(kept)
        else:
            result.skipped.append(f"{name}: empty")
    return result
