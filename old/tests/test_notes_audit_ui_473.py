"""Deep audit of the notes tab, UI half (L-general-473, 474, 479, 485, 487, 488, 489)."""

from __future__ import annotations

from tests._app_js import frontend_text, index_html_text


def test_empty_search_says_private_notes_are_not_searched():
    """L-general-473."""
    assert "Private notes are not searched" in frontend_text("notes-lazy.js")


def test_archived_notes_and_the_bin_open_from_the_notes_menu():
    """L-general-474."""
    html = index_html_text()
    assert 'id="notes-open-archived"' in html and 'id="notes-open-bin"' in html
    assert '"library-archived"' in frontend_text("reveal-targets.js")
    wiring = frontend_text("wiring.js")
    assert "notes-open-archived" in wiring and "notes-open-bin" in wiring


def test_note_text_follows_its_own_direction():
    """L-general-479: Arabic and Hebrew notes read right to left."""
    assert 'dir="auto"' in index_html_text().split('id="entry-content"')[1][:200]
    assert 'content.dir = "auto"' in frontend_text("entry-card.js")
    assert 'title.dir = "auto"' in frontend_text("timeline.js")
    assert 'textarea.dir = "auto"' in frontend_text("note-edit-panels.js")


def test_footnotes_and_task_boxes_are_not_shown_raw_in_previews():
    """L-general-485."""
    assert "function footnoteMarks" in frontend_text("markdown.js")  # boot file: entry-card.js is lazy
    assert "footnoteMarks(" in frontend_text("shell-reminders.js")


def test_a_kept_capture_draft_is_cued_on_the_bar():
    """L-general-487."""
    text = frontend_text("capture-card.js")
    assert "function captureDraftCue" in text and "Draft kept" in text


def test_card_counts_are_asked_once_per_burst():
    """L-general-488."""
    assert "queueMicrotask" in frontend_text("notes-list-load.js").split("function ensureCardCounts")[1][:500]


def test_history_restore_buttons_have_one_name_per_row():
    """L-general-489."""
    text = frontend_text("note-history.js")
    assert text.count("L-general-489") >= 2 and "Put back version ${item.id}" in text
