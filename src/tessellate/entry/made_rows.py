"""Every row an import makes, noted as it is written, so its Undo takes back all of it and nothing else.

Read off the session itself: a note, a document, a picture, a chat or a category counts because this import's own
session wrote it, never because it is newer than some moment (a note the person made beside a long import is newer
too). One it found in the bin and brought back counts with those: Undo puts it in the bin again. With a
`journal` each is on disk before its commit, so an import the app was closed in the middle of still
knows what its first run made (`api/import_resume.py`).
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import event, func, inspect, select

from tessellate.core.database import AuditLog, Bookmark, Category, Conversation, Document, Entry, EntryRevision, MediaUpload, Recording, Reminder

#: The report's name for each kind. `revisions`: `[note, version]`, the old words of a page an import updated.
KINDS = {Entry: "notes", Document: "documents", MediaUpload: "media", Recording: "recordings", Bookmark: "bookmarks",
         Reminder: "reminders", Conversation: "chats", Category: "categories", EntryRevision: "revisions"}
_AT_ONCE = 500


#: A note brought back from the bin is under `notes` and here: it had words before this import, which an Undo gives back.
BACK = "back"


def _out_of_bin(row: object) -> bool:
    was = "is_deleted" if type(row) is Entry else "deleted_at"
    if not hasattr(row, was) or getattr(row, was):
        return False
    return any(inspect(row).attrs[was].history.deleted)


def _named(row) -> object:  # noqa: ANN001
    """What the row is written down as: a revision with the note it is of."""
    return [row.entry_id, row.id] if type(row) is EntryRevision else row.id


class MadeRows:
    """`with MadeRows(session, journal) as made:` around the writing; `made.ids` is `{kind: [id, ...]}`, and
    `made.earlier` the part a cut-off run made."""

    def __init__(self, session, journal: Path | None = None) -> None:  # noqa: ANN001
        self.session = session
        self.earlier = self._read(journal) if journal else {kind: [] for kind in (*KINDS.values(), BACK)}
        self.ids = {kind: list(ids) for kind, ids in self.earlier.items()}
        self._journal, self._file = journal, None
        #: The last event before this import, and its own: what a person did to a note meanwhile is told from both.
        self.log_from = session.scalar(select(func.max(AuditLog.__table__.c.id))) or 0
        self.logged: set[int] = set()

    def __enter__(self) -> MadeRows:
        self._file = open(self._journal, "a", encoding="utf-8") if self._journal else None  # noqa: SIM115  # closed in __exit__
        event.listen(self.session, "after_flush", self._seen)
        return self

    def __exit__(self, *_exc: object) -> None:
        event.remove(self.session, "after_flush", self._seen)
        if self._file:
            self._file.close()

    def _seen(self, session, _context) -> None:  # noqa: ANN001
        fresh = [(KINDS[type(row)], _named(row)) for row in session.new if type(row) in KINDS]
        self.logged |= {row.id for row in session.new if type(row) is AuditLog}
        back = [row for row in session.dirty if type(row) in KINDS and _out_of_bin(row)]
        fresh += [(KINDS[type(row)], row.id) for row in back] + [(BACK, row.id) for row in back if type(row) is Entry]
        for kind, what in fresh:
            self.ids[kind].append(what)
        if fresh and self._file:
            self._file.write("".join(json.dumps(pair) + "\n" for pair in fresh))
            self._file.flush()

    def _read(self, journal: Path) -> dict[str, list]:
        """What an earlier run wrote down that is really there: its last rows may never have been committed."""
        said: dict[str, list] = {kind: [] for kind in (*KINDS.values(), BACK)}
        for line in journal.read_text(encoding="utf-8").splitlines() if journal.exists() else []:
            try:
                kind, what = json.loads(line)
            except ValueError:  # the line the power went in
                continue
            said[kind].append(what)
        return self._kept(said)

    def saved(self) -> MadeRows:
        """After an error and its rollback: only what had been committed by then."""
        self.ids = self._kept(self.ids)
        return self

    def _kept(self, said: dict[str, list]) -> dict[str, list]:
        for model, kind in KINDS.items():
            column, pairs = model.__table__.c.id, model is EntryRevision
            wanted = [what[1] if pairs else what for what in said[kind]]
            here: set[int] = set()
            for at in range(0, len(wanted), _AT_ONCE):  # through the table: no space or bin hides a row
                here |= set(self.session.execute(select(column).where(column.in_(wanted[at : at + _AT_ONCE]))).scalars())
            said[kind] = [what for what, row in zip(said[kind], wanted, strict=True) if row in here]
        return said

    def updated(self) -> list[list[int]]:
        """`[note, version]` for each note already here that this import wrote new words into, by its first old version."""
        fresh, first = set(self.ids["notes"]) - set(self.ids[BACK]), {}
        for entry_id, revision_id in self.ids["revisions"]:
            if entry_id not in fresh:
                first.setdefault(entry_id, revision_id)
        return [[entry_id, revision_id] for entry_id, revision_id in first.items()]
