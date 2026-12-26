"""Source text: the picker is a dialog built by script and the driven check (saved, closed, Ctrl+Z removed it) ran in the app, so the wiring is pinned in the source (L-general-713, BACKLOG 105 item 3)."""

from tests._app_js import frontend_text

PICKER = frontend_text("library-link-groups.js") + frontend_text("library-create-skills.js")


def _picker() -> str:
    start = PICKER.index("bulkUpdateLibraryLinks.quickNote = function (close)")
    return PICKER[start:] + PICKER[PICKER.index("function openLibraryCreatePicker()") :]


def test_the_picker_has_a_field_that_saves_a_note_with_the_quick_notes_toast_and_undo():
    """Why: one of the picker's promises (L-general-713) stays in the source."""
    body = _picker()
    assert 'quick.className = "search-field library-create-quick";' in body
    assert 'field.setAttribute("aria-label", "Type a note");' in body
    assert "await createNoteSafely({ content })" in body
    # The Undo is announceSavedNote's own (pushEntryCreateUndo), as for every other saved note.
    assert "announceSavedNote(result.saved)" in body
    assert "card.append(head, text, quick, list);" in body
    assert "bulkUpdateLibraryLinks.quickNote(() => close())" in body


def test_an_empty_field_saves_nothing_and_a_refusal_keeps_the_words():
    """Why: one of the picker's promises (L-general-713) stays in the source."""
    body = _picker()
    assert "if (!content || field.disabled) return;" in body
    assert "field.disabled = false;" in body and "toast(error.message" in body


def test_the_arrow_keys_walk_the_field_and_the_kinds():
    """Why: one of the picker's promises (L-general-713) stays in the source."""
    assert "const rows = [field, ...list.querySelectorAll(\"button\")];" in _picker()


def test_the_guide_names_the_field():
    """Why: one of the picker's promises (L-general-713) stays in the source."""
    from pathlib import Path

    guide = Path("src/tessellate/ai/help_topics_core_tail.py").read_text(encoding="utf-8")
    assert "saves a note typed in its top field on Enter" in guide
