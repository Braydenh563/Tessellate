"""Source text: the code editor's shell as rearranged on 2026-12-22 (DOCUMENTS_PLAN 21, "The code editor's arrangement").

Layout and presses were measured in Chromium (CHANGELOG has the numbers); these hold the choices a later edit could undo:
one Run with its own menu, a panel head whose actions belong to the tab on show, a problem count with the panel closed,
and rows that carry their tone on an icon.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _fn(source: str, name: str) -> str:
    start = source.index(f"function {name}(")
    indent = source[source.rindex("\n", 0, start) + 1 : start].replace("async ", "")
    return source[start : source.index(f"\n{indent}}}\n", start) + len(indent) + 3]


def test_run_has_one_menu_with_every_way_to_run():
    rows = _fn(_js("documents-file-kind.js"), "docRunMenuRows")
    for command in ("run-selection", "run-cell", "run-tests", "debug", "run-timeout", "panel"):
        assert f'"{command}"' in rows, command
    assert "Input lines" in rows


def test_the_menus_shortcuts_are_read_from_the_command_table():
    kind = _js("documents-file-kind.js")
    assert "DOC_COMMANDS.find((" in _fn(kind, "docRunMenuRow")
    assert not re.search(r'keys: "(Shift|Ctrl|F5)', _fn(kind, "docRunMenuRows"))


def test_run_is_a_split_button_whose_caret_names_itself():
    mount = _fn(_js("documents-file-kind.js"), "docRunMenuMount")
    assert '"split-button-caret"' in mount and '"More ways to run"' in mount
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<div class="split-button hidden" id="doc-run-split">\s*<button id="doc-code-run" class="split-button-main small"', html)


def test_debug_and_tests_are_not_also_rows_of_the_more_menu():
    kind = _js("documents-file-kind.js")
    rows = kind[kind.index("const DOC_CODE_PHONE_ROWS") :][:600]
    assert '"Debug"' not in rows and '"Tests"' not in rows


def test_the_panel_head_shows_only_what_its_tab_can_do():
    show = _fn(_js("documents-code-debug.js"), "docRunHeadSync")
    for part in ("testsButton", "live", "queryButton", "clearButton"):
        assert f"docRun.{part}" in show, part
    assert "docRunHeadSync()" in _fn(_js("documents-code-run.js"), "docRunShowTab")


def test_the_panel_has_no_second_run_button():
    assert "Run again" not in _js("documents-code-debug.js")


def test_stop_is_there_only_while_something_runs():
    """One Stop: the head's goes while the Debug tab's own row has one."""
    assert "docRunHeadSync()" in _fn(_js("documents-code-run.js"), "docRunSetStatus")
    head = _fn(_js("documents-code-debug.js"), "docRunHeadSync")
    assert 'stopButton.classList.toggle("hidden", !docRun.running || Boolean(docRun.debug && tab === "debug"))' in head


def test_clear_is_there_only_with_something_to_clear():
    assert 'clearButton.classList.toggle("hidden", !log?.childElementCount)' in _fn(_js("documents-code-debug.js"), "docRunHeadSync")
    assert "docRunHeadSync()" in _fn(_js("documents-code-run.js"), "docRunClearTab")


def test_arrow_keys_keep_the_focus_on_the_tabs():
    """The arrows reached Console and dropped the focus in its input, so the next arrow did nothing."""
    assert 'docRunShowTab(ids[(next + ids.length) % ids.length], "tab")' in _js("documents-code-debug.js")
    assert 'id === "console" && focus !== "tab"' in _fn(_js("documents-code-run.js"), "docRunShowTab")


def test_shift_f5_stops_any_run_and_works_from_the_run_button():
    assert "docRunStop(" in _fn(_js("documents-code-tools.js"), "docDebugKey") + _fn(_js("documents-code-tools.js"), "docDebugAct")
    assert re.search(r'\$\("doc-code-run"\)\?\.addEventListener\("keydown", \(event\) => docDebugKey\(event\)\)', _js("documents-wiring.js"))


def test_with_nothing_selected_the_whole_statement_runs():
    """The caret's line alone was `function add(a, b) {`: an error for code that is right."""
    assert "docWordAt.statement(" in _fn(_js("documents-code.js"), "docRunSelection")
    assert "while (node.parent?.parent)" in _js("documents-code-tools.js")
    #: Shift+Enter with nothing selected makes a new line: the row must not promise it.
    assert re.search(r'"Run this statement", "run"\), keys: "" \}', _js("documents-file-kind.js"))


def test_whole_lines_selected_leave_out_the_line_the_selection_ends_on():
    """Two lines picked with Shift+Down end at the start of the third: a run and an ask took three."""
    assert "doc.lineAt(Math.max(from, to - 1)).to" in _fn(_js("documents-code.js"), "docRunSelection")
    assert "state.doc.lineAt(Math.max(sel.from, sel.to - 1)).to" in _fn(_js("documents-codekit.js"), "docAssistTarget")


def test_no_name_at_the_caret_is_said_before_the_phone_sheet_closes():
    """Source text: the order of a notice and a closing phone sheet inside one handler, which needs a loaded page."""
    kit = _js("documents-codekit.js")
    said = kit.index('return docAssistSay("Put the cursor on a name first.")')
    assert kit.index("docKit.sheetClose()", said) - said < 120


def test_the_phone_key_row_comes_after_the_page_it_types_into():
    html = (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")
    assert html.index('id="doc-panes"') < html.index('id="doc-phone-bar"')


def test_the_problem_count_is_kept_with_the_panel_closed():
    run = _js("documents-code-run.js")
    ext = _fn(run, "docRunExtension")
    assert "docRun && update.transactions" not in ext and "docProblemsRender()" in ext
    assert "docRunBits.problems(" in _fn(run, "docProblemsRender").split("if (!docRun")[0]


def test_a_row_says_its_tone_on_an_icon_not_a_band():
    theme = _js("documents-cm-theme-rules.js")
    for level in ("error", "warn"):
        rule = re.search(rf'"\.cm-run-row\.is-{level}[^"]*": \{{([^}}]*)\}}', theme)
        assert rule and "backgroundColor" not in rule.group(1), level
    assert "docRunRow.icons" in _fn(_js("documents-code-run.js"), "docRunRow")


def test_debug_says_paused_once_and_starts_in_words():
    render = _fn(_js("documents-code-debug.js"), "docDebugRender")
    assert render.count("Shown while the run is paused.") <= 1
    assert "Start debugging" in render and "setLabel(" in render


def test_the_status_has_a_line_under_the_tabs_on_a_phone():
    """L-general-3254: at 360 "Stopped by an error." was cut to 73px beside seven icons. The tabs and Close fill the first
    row whole, so the status starts the next one, which only the tab's own actions share."""
    phone = CSS[CSS.index("/* The panel on a phone") :][:1600]
    assert "flex: 1 0 calc(100% - var(--target-min))" in phone
    rule = re.search(r"> \.cm-run-status \{([^}]*)\}", phone)
    assert rule and "flex: 1 1 0" in rule.group(1) and "line-clamp" not in rule.group(1)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_one_letter_address_is_not_a_css_error_and_a_real_one_still_is():
    """L-general-3255: the grammar gives `url(x)` an error node; `url(ab)` has none."""
    check = _js("documents-code-check.js")
    bundle = (ROOT / "frontend/vendor/codemirror/codemirror.min.js").read_text(encoding="utf-8")
    script = (
        "delete globalThis.exports; delete globalThis.module; const window = globalThis;"
        "globalThis.navigator = globalThis.navigator || { userAgent: 'node', platform: '' };\n" + bundle + "\n"
        "const docDiagnosticRange = (doc, line) => ({ from: doc.line(line).from, to: doc.line(line).to });\n"
        + check[check.index("function docTreeDiagnostics(") : check.index("//: A misspelt CSS property")]
        + "const CM = globalThis.CM6; const count = (doc) => docTreeDiagnostics(CM, CM.state.EditorState.create({ doc, extensions: [CM.css.css()] })).length;\n"
        "console.log(JSON.stringify([count('a { b: url(x); }'), count('a { b: url(ab); }'), count('a { b: ( ; }')]));"
    )
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=60, check=False)
    assert done.stdout, done.stderr[-600:]
    one, two, broken = json.loads(done.stdout)
    assert (one, two) == (0, 0) and broken >= 1


def test_what_an_ask_is_about_follows_a_selection_made_by_keys():
    kit = _js("documents-codekit.js")
    listener = kit[kit.index('document.addEventListener("selectionchange"') :][:200]
    assert "docAssistSyncScope" in listener
