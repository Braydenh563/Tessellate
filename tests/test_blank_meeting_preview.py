"""Audit 1222 (b3): a meeting with nothing written previewed its empty form, "Agenda · 1. Notes · Decisions ·
- · Action items · [ ]", six cards alike."""

from __future__ import annotations

from tessellate.entry import meetings


def test_a_meeting_with_nothing_written_says_so_and_names_who():
    text = meetings.compose("Sync", "2026-12-22 10:00", ["Sam", "Priya"])
    assert meetings.blank_preview(text) == "No notes yet · with Sam, Priya"
    assert meetings.blank_preview(meetings.compose("Sync")) == "No notes yet"


def test_anything_written_keeps_the_ordinary_preview():
    assert meetings.blank_preview(meetings.compose("Sync", agenda=["Budget"])) == ""
    assert meetings.blank_preview(meetings.compose("Sync", notes="We met.")) == ""
    assert meetings.blank_preview(meetings.compose("Sync") + "- [ ] Send the deck\n") == ""


def test_a_note_that_is_no_meeting_is_left_alone():
    assert meetings.blank_preview("# Ideas\n\n## Notes\n") == ""
