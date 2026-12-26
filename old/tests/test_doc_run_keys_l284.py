"""Source text: key handling is browser behaviour, measured in the running app (Shift+Enter with a selection ran lines 1 to 20, Ctrl+Enter ran the cell, Enter with no selection broke a line); this keeps the bindings and the sheet's rows (L-documents-284)."""

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_run_selection_and_run_cell_have_keys_in_the_editor_and_the_sheet():
    code = (JS / "documents-code.js").read_text(encoding="utf-8")
    tools = (JS / "documents-code-tools.js").read_text(encoding="utf-8")
    assert "...docRunKeys()" in code
    assert '{ key: "Shift-Enter"' in tools and '{ key: "Mod-Enter"' in tools
    commands = (JS / "documents-commands.js").read_text(encoding="utf-8")
    assert 'label: "Run the selected lines", keys: "Shift+Enter"' in commands
    assert 'keys: "Ctrl+Enter"' in commands.split('id: "run-cell"', 1)[1].split("run:", 1)[0]
