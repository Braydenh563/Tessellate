"""Readwise and Kindle highlights in (L-general-994).

One note per highlight, keyed by a hash of the book, the author and the passage, so
`app_import.write` skips every highlight already imported and never touches a note
the person has since edited: a re-import of a file that only grew adds the new
passages and nothing else (the owner's rule, 2026-12-20: add new only)."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import datetime

from tessellate.entry.import_types import Imported, ReadResult, _text

#: Kindle's `My Clippings.txt` separates entries with this line.
_SEPARATOR = re.compile(r"^={5,}\s*$", re.M)
_KINDLE_HEAD = re.compile(r"^(?P<title>|.*?(?<!\s))(?:\s+\((?P<author>[^()]*)\))?\s*$")
_KINDLE_KIND = re.compile(r"^-\s*(?:Your\s+)?(?P<kind>Highlight|Note|Bookmark)", re.I)
_KINDLE_ADDED = re.compile(r"Added on\s+(?P<when>.+?(?<!\s))\s*$", re.I)
_DATE_FORMATS = (
    "%A, %d %B %Y %I:%M:%S %p", "%A, %B %d, %Y %I:%M:%S %p", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M", "%Y-%m-%d",
)


def _when(text: str | None) -> datetime | None:
    text = (text or "").strip().rstrip("Z")
    for form in _DATE_FORMATS:
        try:
            return datetime.strptime(text, form)
        except ValueError:
            continue
    return None


def _key(title: str, author: str, passage: str) -> str:
    """Same book and passage, same key, whatever the spacing or the file it came from."""
    flat = " ".join(f"{title}|{author}|{passage}".lower().split())
    return hashlib.sha1(flat.encode("utf-8")).hexdigest()[:20]


def _highlight(title: str, author: str, passage: str, note: str, when: datetime | None) -> Imported:
    lines = [passage.strip()]
    if note.strip():
        lines.append(f"Note: {note.strip()}")
    lines.append(f"From {title}" + (f" by {author}" if author else ""))
    return Imported(key=_key(title, author, passage), title=title, body="\n\n".join(lines), created=when)


def read_readwise(files: list[tuple[str, bytes]]) -> ReadResult:
    result = ReadResult()
    for name, data in files:
        if not name.lower().endswith(".csv"):
            continue
        text = _text(data)
        if text is None:
            result.skipped.append(f"{name}: not a text file")
            continue
        try:
            rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline="")))
        except csv.Error:
            rows = []
        if not rows or "Highlight" not in rows[0]:
            result.skipped.append(f"{name}: not a Readwise export (no Highlight column)")
            continue
        for row in rows:
            passage = (row.get("Highlight") or "").strip()
            if not passage:
                continue
            result.notes.append(_highlight(
                (row.get("Book Title") or row.get("Title") or "Untitled").strip(),
                (row.get("Book Author") or row.get("Author") or "").strip(),
                passage, row.get("Note") or "", _when(row.get("Highlighted at")),
            ))
    return result


def read_kindle(files: list[tuple[str, bytes]]) -> ReadResult:
    result = ReadResult()
    for name, data in files:
        if not name.lower().endswith(".txt"):
            continue
        text = _text(data)
        if text is None:
            result.skipped.append(f"{name}: not a text file")
            continue
        for block in _SEPARATOR.split(text.lstrip("\ufeff")):
            lines = [line.rstrip() for line in block.strip().splitlines()]
            if len(lines) < 2:
                continue
            kind = _KINDLE_KIND.match(lines[1])
            if kind is None:
                continue
            if kind["kind"].lower() == "bookmark":
                continue
            head = _KINDLE_HEAD.match(lines[0].strip())
            passage = "\n".join(lines[2:]).strip()
            if not passage:
                continue
            added = _KINDLE_ADDED.search(lines[1])
            when = _when(added["when"]) if added else None
            if kind["kind"].lower() == "note":
                passage = f"My note: {passage}"
            result.notes.append(_highlight(head["title"].strip() or "Untitled", (head["author"] or "").strip(), passage, "", when))
    return result
