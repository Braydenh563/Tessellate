"""What the Library's Bin lists: every kind that waits there, newest binned first, and how many there are in all.

The recycle bin under its honest name: the app has one place deleted things wait, so the Library shows that and not a
second list. `routes_bin.py` has the way out."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.api.found_words import FoundWords
from tessellate.api.library_clip import _clip, _first_inline_image_url, title_and_preview
from tessellate.core import deps, file_bin, reading_bin, recordings
from tessellate.entry import bin as other_bin
from tessellate.entry import kept_bin, study_sets
from tessellate.entry.holds import of_document
from tessellate.repo import library as library_repo
from tessellate.repo import study as study_repo


def page(session: Session, words: FoundWords, limit: int) -> tuple[list[dict], int, int]:
    """The newest `limit` of each kind that have these words (all of them, without words), how many the bin holds, and
    how many of those have the words. No index holds the bin, so each is read by its own words, the whole text."""
    kinds = [*_others(session, words.narrows), *_kept(session), _files(session)]
    in_bin = library_repo.binned_note_count(session) + sum(len(rows) for rows, _, _ in kinds)
    if words.narrows:
        notes = [entry for entry in library_repo.binned_notes(session, None, open_text=True) if words.said_in(entry.content)]
        kinds = [([row for row in rows if words.said_in(said(row))], item, said) for rows, item, said in kinds]
        found = len(notes) + sum(len(rows) for rows, _, _ in kinds)
    else:
        notes, found = library_repo.binned_notes(session, limit), in_bin
    items = _notes(session, notes[:limit])
    for rows, item, _ in kinds:
        items.extend(item(row) for row in rows[:limit])
    return items, in_bin, found


def told(counts: dict[str, int], truncated: dict[str, int], shown: int, in_bin: int, found: int) -> None:
    """The bin's own total on its chip: it said 200 with 600 notes in it, beside a button that deletes them all for good."""
    if in_bin:
        counts["archived"] = in_bin
    if found > shown:
        truncated["archived"] = in_bin


def first_image_by_entry(session: Session, entry_ids: list[int]) -> dict[int, int]:
    """The first image attachment of each note, one query for the page."""
    thumb_by_entry: dict[int, int] = {}
    if entry_ids:
        for owner_id, attachment_id in library_repo.first_images(session, entry_ids):
            thumb_by_entry.setdefault(owner_id, attachment_id)
    return thumb_by_entry


def _row(subtype: str, row, title: str, preview: str, noun: str, size: int, mime=None) -> dict:  # noqa: ANN001
    """One thing in the bin; the keys every kind shares."""
    return {
        "kind": "archived",
        "subtype": subtype,
        "id": row.id,
        "title": title,
        "preview": preview,
        "updated_at": row.deleted_at.isoformat(),
        "detail": f"{noun}, in the bin",
        "size": size,
        "entry_id": None,
        "mime": mime,
        "pinned": False,
        "thumb_attachment_id": None,
        "thumb_url": None,
    }


def _notes(session: Session, rows: list) -> list[dict]:
    """A private note is named as one and shows nothing it says, as in the live list: left out, one deleted could not be
    brought back once its Undo had gone, and Empty the bin took it uncounted."""
    thumbs = first_image_by_entry(session, [entry.id for entry in rows if not entry.is_private])
    items = []
    for entry in rows:
        content = "" if entry.is_private else entry.content or ""
        title, preview = title_and_preview(content, "Private note" if entry.is_private else "Empty note")
        thumb = thumbs.get(entry.id)
        items.append(
            {
                "kind": "archived",
                "subtype": "note",
                "id": entry.id,
                "title": title,
                "preview": _clip(preview),
                "updated_at": (entry.deleted_at or entry.created_at).isoformat(),
                "detail": "in the bin",
                "size": len(content),
                "entry_id": entry.id,
                "mime": None,
                "pinned": False,
                "private": entry.is_private,
                "thumb_attachment_id": thumb,
                #: A pasted picture is in the note's words, not a file of its own: the bin shows it as the live list does.
                "thumb_url": None if thumb else _first_inline_image_url(content),
            }
        )
    return items


def _reading_title(reading) -> str:  # noqa: ANN001
    where = f"page {reading.page + 1} of " if reading.field == "page" else ""
    return f"Reading of {where}{reading.label or 'a file'}"


def _document(doc) -> dict:  # noqa: ANN001
    said = _clip(doc.content or "")
    return _row("document", doc, doc.title or "Untitled", said, "a document", len(doc.content or "")) | of_document(doc, said)


def _others(session: Session, narrows: bool) -> list[tuple]:
    """`(rows, a row as an item, a row's words)` for documents and reminders. A set made from a note that is private now
    keeps its name and shows no more, as on the shelves, and no search can probe it."""
    documents, reminders = other_bin.binned(session)
    held = study_repo.held_ids(session, {doc.id for doc in documents})
    return [
        ([doc for doc in documents if not narrows or doc.id not in held],
         lambda d: _row("document", d, d.title or "Untitled", "", "a document", 0) | {"detail": study_sets.HELD} if d.id in held else _document(d),
         lambda d: f"{d.title or 'Untitled'} {d.content or ''}"),
        (reminders,
         lambda r: _row("reminder", r, r.text or "Reminder", "", "a reminder", len(r.text or "")),
         lambda r: r.text or "Reminder"),
    ]


def _kept(session: Session) -> list[tuple]:
    """Deleted OCR readings, restored to the page or the file they were read from (WORLD_CLASS_PLAN 28.4 row 2);
    recordings, their audio kept until the bin is emptied (28.5 row 6); and what a person keeps (L-general-3330), of
    which one behind a locked private space or lock shows its sealed name."""
    held = kept_bin.kinds_held(session)
    marks, goals, people = (kept_bin.binned(session, kind) if kind in held else [] for kind in ("bookmark", "goal", "contact"))
    return [
        (reading_bin.binned(session) if "reading" in held else [],
         lambda r: _row("reading", r, _reading_title(r), _clip(r.text or ""), "a reading", len(r.text or "")),
         lambda r: f"{_reading_title(r)} {r.text or ''}"),
        (recordings.binned(session) if "recording" in held else [],
         lambda r: _row("recording", r, r.title or "Recording", "", "a recording", r.size_bytes, r.mime),
         lambda r: r.title or "Recording"),
        (marks,
         lambda m: _row("bookmark", m, m.title or m.url, m.url if m.title else "", "a bookmark", len(m.note or "")),
         lambda m: f"{m.title or ''} {m.url} {m.note or ''}"),
        (goals, lambda g: _row("goal", g, g.title, "", "a list" if g.kind == "list" else "a goal", 0), lambda g: g.title),
        (people, lambda c: _row("contact", c, c.name, "", "a contact", 0), lambda c: c.name),
    ]


def _files(session: Session) -> tuple:
    """Deleted pictures and files (L-general-4623)."""
    return file_bin.binned(session, deps.get_config().data_dir), _file, lambda held: held.title


def _file(held: file_bin.Held) -> dict:
    """Its id is its token in the bin."""
    noun = "a picture" if held.picture else "a file"
    return {
        "kind": "archived",
        "subtype": "picture" if held.picture else "file",
        "source": held.kind,
        "id": held.token,
        "title": held.title,
        "preview": "",
        "updated_at": held.deleted_at.isoformat(),
        "detail": f"{noun}, in the bin",
        "size": held.size,
        "entry_id": None,
        "mime": held.mime,
        "pinned": False,
        "thumb_attachment_id": None,
        "thumb_url": f"/media/binned/{held.token}" if held.picture else None,
    }
