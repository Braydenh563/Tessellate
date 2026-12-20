"""Source text: a phone's note card offers Edit in its menu (L-general-621).

A phone's card draws only its "More actions" button, so editing took opening
the note first. The menu's Manage group now leads with Edit when the card's
own Edit button is not drawn. Select was already in the notes list's own menu
on a phone. Measured at 390x844: Manage lists Edit, Select, Duplicate, Make
private, History, each 44px; Edit opens the editor. At 1440 there is no Edit row.
"""
from pathlib import Path

from tests._js_scope import unwrapped

TEXT = unwrapped((Path(__file__).resolve().parents[1] / "frontend" / "js" / "entry-menu.js").read_text(encoding="utf-8"))


def test_edit_is_offered_only_where_the_cards_button_is_not_drawn():
    assert "const edit = cardEdit && !cardEdit.offsetParent && {" in TEXT
    assert """menu.closest("li")?.querySelector('.entry-actions > button[title="Edit this note"]')""" in TEXT


def test_edit_leads_the_manage_group_and_opens_the_editor():
    assert '"ph:sliders-horizontal Manage", [...(edit ? [edit] : []), ...[select, ...manage].filter(Boolean)]' in TEXT
    assert 'label: "ph:pencil-simple Edit", title: "Edit this note", run: () => openNoteEditor(entry.id)' in TEXT
