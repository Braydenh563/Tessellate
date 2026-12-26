"""L-timeline-1724: a link to a note in the bin is not counted, as it is not shown."""

from __future__ import annotations

from tessellate.api import chat_pool
from tessellate.core.database import Entry, EntryLink
from tessellate.entry import manager


def test_a_link_to_a_binned_note_is_not_counted(app_state, session):
    a, b, c = (Entry(content=name) for name in ("a", "b", "c"))
    session.add_all([a, b, c])
    session.flush()
    session.add_all([EntryLink(source_entry_id=a.id, target_entry_id=b.id), EntryLink(source_entry_id=c.id, target_entry_id=a.id)])
    session.commit()
    manager.soft_delete_entry(session, b)
    assert manager.links_count_bulk(session, [a.id, c.id]) == {a.id: 1, c.id: 1}
    assert chat_pool._link_counts(session, [a.id]) == {a.id: 1}
