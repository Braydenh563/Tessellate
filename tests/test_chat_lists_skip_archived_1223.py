"""L-general-4803: Chat's lists hold the notes its counts count."""

from __future__ import annotations

from tessellate.ai import tools
from tessellate.entry import manager


def test_an_archived_note_is_in_no_list_or_count(client, session):
    kept = manager.create_entry(session, "# Kept plan\n\n#plan", category_name="Work")
    gone = manager.create_entry(session, "# Old plan\n\n#old", category_name="Work")
    manager.archive_entry(session, gone)
    session.commit()

    def run(name, **args):
        return tools.execute_tool(session, name, args)

    assert [n["id"] for n in run("list_notes", category="Work")["notes"]] == [kept.id]
    assert run("count_notes")["total"] == 1
    assert run("count_notes", category="Work")["count"] == 1
    assert run("count_notes", tag="old")["count"] == 0
    assert run("list_categories")["total_notes"] == 1
    assert "old" not in [t["name"] for t in run("list_tags")["tags"]]
