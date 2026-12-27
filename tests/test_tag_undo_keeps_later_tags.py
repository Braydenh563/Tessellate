"""Undo of a tag act takes back its own change and no later one."""

from __future__ import annotations

from tessellate.ai import commands
from tessellate.entry import manager


def test_undo_of_a_tag_act_keeps_a_tag_added_since(session):
    note = manager.create_entry(session, "# Standup\n\nNotes.", category_name="Work", tags=["work", "old"])
    session.commit()
    done = commands.run(session, [{"name": "tag_note", "arguments": {"note_ids": [note.id], "add": ["urgent"], "remove": ["old"]}}])
    manager.update_entry(session, manager.get_entry(session, note.id), tags=["work", "urgent", "mine"])
    commands.run(session, done["undo"])
    assert sorted(manager.entry_tags(manager.get_entry(session, note.id))) == ["mine", "old", "work"]
