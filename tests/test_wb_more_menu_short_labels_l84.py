"""L-general-84: the phone's More board commands rows show the short menu name."""
from tests._app_js import script_file_text


def test_more_menu_rows_use_short_name_with_sentence_as_tooltip():
    js = script_file_text("whiteboard-commands.js")
    assert "label: `${command.icon} ${command.menu || command.label}`" in js
    assert "title: command.keys ? `${command.label} (${command.keys})` : command.label" in js
    assert 'label: "Suggest a name for this board from what is on it", menu: "Suggest a name"' in js
