"""What an export writes (split from `routes_settings_transfer.py`, at its size cap)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from tessellate.core.database import Entry
from tessellate.repo import categories as categories_repo
from tessellate.repo import relations
from tessellate.repo.content import walk as content_walk


def export_rows(
    session: Session, kinds: tuple = ("note", "board"), leave_private: bool = False
) -> tuple[list, list[Entry], list]:
    """Everything the user owns, including binned entries, an export
    should never silently drop data. The notes and boards come from the one
    export walker (`repo/content.walk`), the folder export's own. Private notes
    go out readable unless the person left them out, and their links with them."""
    categories = categories_repo.all_rows(session)
    entries = [row for _adapter, row in content_walk(session, kinds)]
    links = relations.all_rows(session)
    if leave_private:
        entries = [e for e in entries if not e.is_private]
        kept = {e.id for e in entries}
        links = [link for link in links if link.source_entry_id in kept and link.target_entry_id in kept]
    return categories, entries, links
