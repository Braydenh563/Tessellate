"""The front-matter keys this app's Markdown export writes and its import
reads back (moved out of routes_settings_transfer.py to keep that route file
under its size cap; L-world-class-172, 173)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import vault
from tessellate.core.database import Entry
from tessellate.entry import manager, manager_private, manager_text
from tessellate.repo import memberships

#: The keys the app reads into its own fields (and writes on export); every
#: other key stays in the note's text as a property (GRAPH_PLAN KG4).
_APP_KEYS = {"category", "tags", "created", "updated", "pinned", "private", "also-in", "note-groups"}


def keep_exported_state(session: Session, entry, meta: dict) -> bool:
    """Put back the date, pin, extra categories and groups an exported note
    carried; True when anything changed (the caller commits)."""
    if meta.get("created"):
        entry.created_at = meta["created"]
    if meta.get("pinned"):
        entry.pinned = True
    if meta.get("also_in"):
        space = manager.entry_space(entry)
        memberships.set_also_in(
            session, entry, [manager.get_or_create_category(session, n, workspace_id=space) for n in meta["also_in"]]
        )
    for name in meta.get("groups") or []:
        memberships.add_notes(session, memberships.ensure_group(session, name).id, [entry.id])
    return bool(meta.get("created") or meta.get("pinned") or meta.get("also_in") or meta.get("groups"))


#: Why an exported private note is left out while the vault is shut: it must never land readable.
LOCKED_PRIVATE = "a private note. Unlock private notes, then import it again."


def create_from_file(session: Session, meta: dict, body: str):  # noqa: ANN202
    """One imported file as a note; a `private: true` one is sealed before its first commit."""
    private = bool(meta.get("private"))
    entry = manager.create_entry(
        session,
        body,
        category_name=meta.get("category") or manager.UNCATEGORISED,
        tags=meta.get("tags") or [],
        ai_confidence=100 if meta.get("category") else 0,
        commit=not private,
    )
    if private:
        manager_private.set_private(session, entry, True)
        session.commit()
        manager_private.scrub_private_leftovers(session)
    return entry


def locked_out(meta: dict) -> bool:
    """A private file and no key to seal it with."""
    return bool(meta.get("private")) and vault.key() is None


def exported_memberships(found: dict) -> dict:
    """The export's `also-in` and `note-groups` lists, as the note's fields."""
    keys = (("also-in", "also_in"), ("note-groups", "groups"))
    return {name: [v for v in found[key] if v] for key, name in keys if found.get(key)}


def unexported_lines(block: str) -> list[str]:
    """The front matter's lines without the keys this app's export wrote."""
    kept: list[str] = []
    skipping = False
    for line in block.rstrip("\n").split("\n")[1:-1]:
        head = line.partition(":")[0].strip().lower()
        if line[:1] not in (" ", "\t", "-") and ":" in line:
            skipping = head in _APP_KEYS
        if not skipping:
            kept.append(line)
    return kept


def is_own_note(session: Session, created, text: str) -> bool:
    """Whether a live note made at `created` (the export's own stamp) with exactly this text is here already."""
    if created is None:
        return False
    rows = session.scalars(select(Entry).where(Entry.created_at == created, Entry.is_board == False, Entry.is_deleted == False))  # noqa: E712
    return any(manager_text.readable_content(row).strip() == text for row in rows)
