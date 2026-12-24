"""Contacts: the form, the search and a locked delete (bug hunt, 2026-12-22)."""

from tests._app_js import frontend_text

JS = frontend_text("contacts.js")


def _fn(name: str) -> str:
    at = JS.index(f"function {name}(")
    return JS[at : JS.index("\n}\n", at)]


def test_a_removed_row_is_a_change_and_keeps_the_focus():
    body = _fn("contactRemoveButton")
    assert 'new Event("input", { bubbles: true })' in body and "?.focus()" in body


def test_an_earlier_search_never_replaces_a_later_one():
    body = _fn("renderContacts")
    assert body.index("await contactPages(q)") < body.index("if (turn !== renderContacts.turn) return;") < body.index("replaceChildren(")


def test_a_locked_contact_comes_back_from_the_bin_not_from_its_placeholder():
    """It could not be undone while Undo made a contact again from the words on screen; the bin keeps the row (L-general-3330)."""
    body = _fn("deleteContact")
    assert "`/bin/contact/${page.id}/restore`" in body and "page.name, " in body
    assert '"/contacts"' not in body and "is_private" not in body


def test_enter_in_a_field_keeps_the_form():
    assert "ok.click();" in _fn("contactFormActions")


def test_leaving_the_form_asks_before_typed_words_go():
    """Escape, the X and Cancel threw the whole form away. They ask now, as the note editor does.
    Source text: the scripts run in no browser under pytest."""
    ask = _fn("askBeforeLeaving")
    assert "confirmDialog(`Discard your changes to ${what}?`" in ask and 'event.key !== "Escape"' in ask
    assert '.closest(".sheet-close")' in ask and 'window.addEventListener("keydown", onKey, true)' in ask
    assert JS.count("askBeforeLeaving(card, close, () => dirty, ") == 2
    assert JS.count("contactFormActions(leave, save, ") == 2
