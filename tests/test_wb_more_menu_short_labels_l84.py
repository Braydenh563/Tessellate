"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

L-general-84: the phone's More board commands rows show the short menu name."""
from tests._app_js import script_file_text


def test_more_menu_rows_use_short_name_with_sentence_as_tooltip():
    """Source text: the row clip is measured at 390 in a browser; this pins the short name as the label and the sentence as the tooltip."""
    js = script_file_text("whiteboard-commands.js")
    assert "label: `${command.icon} ${command.menu || command.label}`" in js
    assert "title: command.keys ? `${command.label} (${chordLabel(command.keys)})` : command.label" in js
    assert 'label: "Suggest a name for this board from what is on it", menu: "Suggest a name"' in js
