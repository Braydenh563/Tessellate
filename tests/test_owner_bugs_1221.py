"""Source text: the layout was measured in the running app (sweep numbers in CHANGELOG); a browser is not run here. Owner bugs 2026-12-21: add buttons under their sections, the switch gap, the folder field room and one ring."""

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
CSS = Path(__file__).resolve().parent.parent / "frontend" / "css"


def test_each_add_button_sits_under_its_own_section() -> None:
    src = (JS / "contacts.js").read_text(encoding="utf-8")
    assert 'contactSection("Contact details", [details.list, addDetail], "")' in src
    assert 'contactSection("Fields", [fields.list, addField], "")' in src
    assert "addRow" not in src[src.index("function openContactEditor") : src.index("function dayValue")]


def test_the_private_switch_has_a_gap_above_it() -> None:
    css = (CSS / "inbox-lazy.css").read_text(encoding="utf-8")
    assert ".contact-form .setting-check {\n  margin-top: var(--space-3);" in css


def test_the_folder_row_keeps_room_for_the_kebab_and_draws_one_ring() -> None:
    css = (CSS / "chat-folders-lazy.css").read_text(encoding="utf-8")
    assert "padding: 0 calc(var(--target-min) + var(--space-1)) 0 0;" in css
    # Only while the field holds the focus: a ring is dropped only where another one is drawn (test_hover_focus_pairs).
    assert ".conv-folder-toggle:has(.conv-folder-input:focus) {\n  outline: none;" in css
