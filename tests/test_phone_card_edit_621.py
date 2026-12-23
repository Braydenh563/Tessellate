"""Source text: a phone's note card offers Edit in its menu (L-general-621).

A phone's card draws only its "More actions" button, so editing took opening
the note first. The menu now leads with Edit when the card's own Edit button is
not drawn: it was inside Manage, one press further (w-dsgn-notes-1222). Select was already in the notes list's own menu
on a phone. Measured at 390x844: Edit is the first row, 44px, and opens the editor
in two presses, not three. At 1440 there is no Edit row.
"""
from pathlib import Path

from tests._js_scope import unwrapped

TEXT = unwrapped((Path(__file__).resolve().parents[1] / "frontend" / "js" / "entry-menu.js").read_text(encoding="utf-8"))


def test_edit_is_offered_only_where_the_cards_button_is_not_drawn():
    assert "if (cardEdit && !cardEdit.offsetParent) menu.prepend(" in TEXT
    assert """menu.closest("li")?.querySelector('.entry-actions > button[title="Edit this note"]')""" in TEXT


def test_edit_leads_the_menu_and_opens_the_editor():
    assert TEXT.index("\n  cardlessEdit(menu, entry);") < TEXT.index("if (move) menu.appendChild(")
    assert 'label: "ph:pencil-simple Edit", title: "Edit this note", run: () => openNoteEditor(entry.id)' in TEXT
