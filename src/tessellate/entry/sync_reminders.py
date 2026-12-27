"""Reminders and events as `sync_rows` carries them (L-general-3191): the words, the times, done, the bin, and the note
or document one is on."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai import event_times, recognise_reminders, reminder_detail
from tessellate.ai.reminder_parser import PRIORITIES
from tessellate.core import clock, ics_zones
from tessellate.core.database import Document, Entry, Reminder, private_step_reminders
from tessellate.entry.sync_facts import iso, when
from tessellate.entry.sync_rows import Kind
from tessellate.entry.sync_segments import _find, note_sid
from tessellate.repo import reminders

_TIMES = ("due_at", "end_at", "deleted_at", "done_at")
_COUNTS = {"alert_minutes": 43200, "repeat_day": 31}


def _skips_of(line: dict) -> str | None:
    """The days a synced series leaves out, as the store keeps them: only what reads as one."""
    return event_times.kept_skips(event_times.skipped(json.dumps(line.get("skip_dates") or [])))


def _zone_of(line: dict) -> str | None:
    """The zone a synced repeat keeps: only one that can be read back."""
    name = str(line.get("repeat_zone") or "")[:120]
    return name if name and ics_zones.zone_named(name) else None


class Reminders(Kind):
    name = "reminder"
    said = "reminder"
    model = Reminder

    def owners(self, session: Session, names: Any) -> dict[int, dict[str, str] | None]:
        # Columns, not rows: a note's words are not needed to name it.
        notes = {n.id: n for n in session.execute(select(Entry.id, Entry.client_key, Entry.is_private)
                                                  .where(Entry.id.in_(select(Reminder.entry_id))))}
        docs = {d.id: d for d in session.execute(select(Document.id, Document.is_private)
                                                 .where(Document.id.in_(select(Reminder.document_id))))}
        out: dict[int, dict[str, str] | None] = {}
        stepped = private_step_reminders(session, session.scalars(select(Reminder.id)).all())
        for i, note_id, doc_id in session.execute(select(Reminder.id, Reminder.entry_id, Reminder.document_id)):
            note, doc = notes.get(note_id), docs.get(doc_id)
            if i in stepped or any(owner is not None and owner.is_private for owner in (note, doc)):
                out[i] = None
            elif note is not None:
                out[i] = {"note": note_sid(note, names.device)}
            elif doc is not None:
                out[i] = {"document": names.of("document", doc.id)}
        return out

    def record(self, row: Reminder) -> dict[str, Any]:
        return {"text": row.text, "description": row.description or "", "location": row.location or "",
                "people": reminder_detail.as_list(json.loads(row.people or "[]")), "kind": row.kind or "reminder",
                "done": bool(row.done), "priority": row.priority or "normal", "importance": row.importance or "normal",
                "recurring": row.recurring or "none", **{k: getattr(row, k) for k in _COUNTS},
                **{k: iso(getattr(row, k)) for k in _TIMES},
                **({"skip_dates": json.loads(row.skip_dates)} if row.skip_dates else {}),
                **({"repeat_zone": row.repeat_zone} if row.repeat_zone else {})}

    def values(self, line: dict) -> dict[str, Any]:
        text, times = str(line.get("text") or "").strip()[:500], {k: clock.naive_utc(when(line.get(k))) for k in _TIMES}
        if not text or times["due_at"] is None:
            raise ValueError("a reminder needs its words and its time")
        counts = {k: line.get(k) for k in _COUNTS}
        return {
            "text": text, "description": str(line.get("description") or "")[:2000],
            "location": str(line.get("location") or "")[:200], "people": json.dumps(reminder_detail.as_list(line.get("people") or [])),
            "kind": line["kind"] if line.get("kind") in ("event", "alarm", "meeting") else "reminder",
            "priority": line["priority"] if line.get("priority") in PRIORITIES else "normal",
            "importance": reminder_detail.importance_of(line.get("importance")),
            "recurring": recognise_reminders.kept_repeat(str(line.get("recurring") or "none")),
            "repeat_zone": _zone_of(line),
            **{k: n if type(n) is int and 0 < n <= _COUNTS[k] else None for k, n in counts.items()},
            "skip_dates": _skips_of(line),
            # `done` stamps `done_at` with now, so the time it was ticked is set after it.
            "done": line.get("done") is True, **times}

    def owned_by(self, session: Session, names: Any, line: dict) -> dict[str, int] | None:
        note_id, doc_id = line.get("note"), line.get("document")
        if isinstance(note_id, str):
            note = _find(session, names.device, note_id)
            return {"entry_id": note.id, "document_id": None} if note is not None and not note.is_private else None
        if isinstance(doc_id, str):
            local = names.local("document", doc_id)
            doc = session.get(Document, local) if local is not None else None
            return {"entry_id": None, "document_id": doc.id} if doc is not None and not doc.is_private else None
        return {"entry_id": None, "document_id": None}

    def remove(self, session: Session, names: Any, row: Reminder, private: bool) -> bool:
        if row.deleted_at is None:
            reminders.move_to_bin(session, row)
        reminders.purge(session, row)
        return True

    def end(self, session: Session, names: Any, row: Reminder) -> bool:
        """To the bin here, where its words can still be reached; one in it already stays till that is emptied."""
        if row.deleted_at is not None:
            return False
        reminders.move_to_bin(session, row)
        return True

    def words(self, row: Reminder) -> str:
        return row.text[:80]
