"""What an app's import finds in the Bin: importing a folder again after its Undo brings the notes themselves back out of
it, with their history, files, links and category. Made anew beside them, each was there twice after a Restore all."""

from __future__ import annotations

import importlib

from sqlalchemy import select

from tessellate.core.database import Entry, Reminder
from tessellate.entry import provenance
from tessellate.entry.bin import including_binned
from tessellate.entry.manager_text import readable_content
from tessellate.entry.properties import lift_title


class Waiting:
    """The binned notes (or `boards`) an import made, by what each came from. Its ids are read once, its words only for a
    key that is asked about."""

    def __init__(self, session, *, boards: bool = False) -> None:  # noqa: ANN001
        self._session, self._ids = session, {}
        binned = select(Entry.source_path, Entry.id).where(Entry.is_deleted.is_(True), Entry.is_board.is_(boards), Entry.source_path != "")
        for path, entry_id in session.execute(binned.order_by(Entry.id.desc())):  # newest first
            self._ids.setdefault(provenance.path_key(path), []).append(entry_id)

    def rows(self, key: str) -> list[Entry]:
        #: A sealed note remembers a digest of its key (`provenance.sealed_path`).
        ids = [*self._ids.get(key, ()), *self._ids.get(provenance.hidden_path(key), ())]
        return [entry for entry_id in ids if (entry := self._session.get(Entry, entry_id)) is not None and entry.is_deleted]

    def note(self, key: str, words: str, private: bool = False) -> Entry | None:
        """The one that says exactly this. One with other words in it stays in the Bin: they are the person's, or the file
        has changed since, and the import makes what the file says now. Nor does an open note come back for a file that says it is `private`."""
        words = lift_title(words).strip()
        return next((entry for entry in self.rows(key) if entry.is_private >= private and readable_content(entry).strip() == words), None)


def reminders(session, entry: Entry, due: list[dict]) -> tuple[list[int], list[dict]]:  # noqa: ANN001
    """Its own reminders out of the bin with it: `(their ids, the ones it never had)`."""
    from tessellate.repo import reminders as reminder_repo

    with including_binned(session):
        held = {row.text: row for row in session.scalars(select(Reminder).where(Reminder.entry_id == entry.id).order_by(Reminder.id))}
    back = [held[one["text"]] for one in due if one["text"] in held]
    ids = [row.id for row in back if row.deleted_at is not None]
    for row in back:
        reminder_repo.restore(session, row)
    return ids, [one for one in due if one["text"] not in held]


def read_again(session, entries: list[Entry]) -> None:  # noqa: ANN001
    """Contacts made or opened while these were in the bin were matched without them."""
    names = importlib.import_module("tessellate.entry.name_matching")
    for entry in entries:
        names.read_note(session, entry)
