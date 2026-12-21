"""Source text: these are editor behaviours in browser JavaScript; each was also driven in Chromium (commit notes).

L-documents-214 (Format on Python), 217 (rename), 218 (prompt checks), 229 (assistant cap).
"""

from __future__ import annotations

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text()


def test_format_does_not_call_python_already_formatted():
    text = _read("documents-code-format.js")
    assert "There is no full formatter for this language here." in text


def test_assistant_clips_to_the_routes_cap_and_says_so():
    kit = _read("documents-codekit.js")
    assert "DOC_ASSIST_MAX = 200000" in kit and "clipped: true" in kit
    route = (Path(__file__).resolve().parents[1] / "src/tessellate/api/routes_code_assist.py").read_text()
    assert "max_length=200_000" in route


def test_prompt_dialog_checks_a_value_in_place():
    assert "check = null" in _read("dialogs.js")
    assert "check: (text)" in _read("documents-code-tools.js")


def test_rename_refuses_reserved_words_and_leaves_members_alone():
    tools = _read("documents-code-tools.js")
    assert "docRenameSymbol.reserved" in tools and "is a reserved word" in tools
    assert 'text[ref.from - 1] === "."' in tools


def test_saving_a_snippet_under_a_taken_name_asks_replace_or_keep_both():
    """L-documents-219: Chromium showed the question for a second "dupname"; Keep both made a fifth row."""
    kit = _read("documents-codekit.js")
    assert "Replace its code, or keep both?" in kit and 'cancelLabel: "Keep both"' in kit


def test_gutters_and_the_run_panel_have_names_for_a_screen_reader():
    """L-documents-221: Chromium: panel role region "Run output", the lint mark "Error on this line", the breakpoint gutter hidden."""
    assert 'panel.setAttribute("role", "region")' in _read("documents-ide.js")
    ide = _read("documents-ide.js")
    assert "function docIdeGutterNames(" in ide and "Error on this line" in ide
    assert ".cm-color-swatch::after" in _read("documents-cm-theme-rules.js")


def test_a_disabled_run_button_says_why_in_its_title():
    """L-documents-231, moved by L-documents-294 (the dock line is gone): the title carries the reason."""
    tools = _read("documents-code-tools.js")
    assert "Running Python needs the Python package: install it in Settings, Packages" in tools
    assert "doc-code-run-why" not in tools
