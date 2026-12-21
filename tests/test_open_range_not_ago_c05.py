"""C-05 (audit 1221): "before March" is an open range from 1970; it names no past day, so no "N days ago"."""
from datetime import date

from tessellate.ai import composer_named_days
from tessellate.ai.composer_read import NoteView


def test_before_march_names_no_past_day():
    view = NoteView.__new__(NoteView)
    view.note = {"id": 1, "title": "Passport", "content": "Remember to renew passport before March, takes six weeks", "created_at": "2026-12-21T09:00:00"}
    view.written = date(2026, 12, 21)
    days = composer_named_days._days_named(view, date(2026, 12, 21), "past")
    assert all(d.year > 1970 for d, _ in days), days
