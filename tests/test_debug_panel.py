"""The debugger's panel, gutter and keys (DOCUMENTS_PLAN 23, I2; Brief 70).

The four views (Variables, Watch, Call stack, Breakpoints) and the five
actions (Continue, Step over, Step in, Step out, Stop) on VS Code's keys, in
the run panel's Debug tab and the editor's breakpoint lane. Driven in
Chromium by `scratchpad/ui-sweeps/code-debug.js` (a session per language)
and measured for a finger by touch.js's "Debug tab" row; these hold the
shape the sweeps found working.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tessellate.core import runtable
from tests._app_js import documents_text, with_pieces

ROOT = Path(__file__).resolve().parents[1]
CODE = with_pieces("documents-code.js")
DOCS = documents_text()


def _function(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    return text[start : text.index("\n}\n", start) + 3]


def _with_parts(text: str, name: str) -> str:
    """A function and the parts hung on it (L-documents-232: `docRunPanel.parts`, `docDebugView.parts`)."""
    start = text.index(f"function {name}(")
    return text[start : text.index("\n};\n", text.index(f"{name}.parts = {{")) + 4]


def test_the_keys_are_vscodes_and_the_stepping_ones_wait_for_a_session():
    ext = _function(CODE, "docDebugExtension")
    for key in ('"F5"', '"Shift-F5"', '"F9"', '"F10"', '"F11"', '"Shift-F11"'):
        assert f"key: {key}" in ext, key
    #: F11 is Focus mode's (documents.js) unless a session is on, as VS Code
    #: shares it with full screen; F10 and Shift+F11 likewise wait.
    assert '{ key: "F11", run: () => docDebugOn() && docDebugAct("in") }' in ext
    focus = DOCS[DOCS.index('if (event.key !== "F11"') :]
    assert "if (docDebugOn()) return;" in focus[:400]


def test_the_palette_rows_name_the_same_keys():
    table = DOCS[DOCS.index("// DOC-COMMANDS-BEGIN") : DOCS.index("// DOC-COMMANDS-END")]
    for ident, keys in (("debug", "F5"), ("debug-breakpoint", "F9"), ("debug-over", "F10"),
                        ("debug-in", "F11 while debugging"), ("debug-out", "Shift+F11"), ("debug-stop", "Shift+F5")):
        row = table[table.index(f'id: "{ident}"') :]
        assert f'keys: "{keys}"' in row[: row.index("run:")], ident


def test_the_debug_tab_is_a_tab_strip_and_four_views():
    panel = _with_parts(CODE, "docRunPanel")
    #: Brief 71's dock: Debug is a row of `DOC_PANEL_TABS`, its pane the view.
    assert 'tabList.className = "tabs-line cm-panel-tabs";' in panel and 'tabList.setAttribute("role", "tablist");' in panel
    assert '["debug", parts.pane("debug", debugView)]' in panel
    assert '{ id: "debug", label: "Debug", keys: "Ctrl+Shift+D" }' in CODE
    view = _with_parts(CODE, "docDebugView")
    assert 'view.setAttribute("role", "tabpanel");' in view
    for title in ('"Variables"', '"Watch"', '"Call stack"', '"Breakpoints"'):
        assert title in view
    for cmd in ('"continue"', '"over"', '"in"', '"out"', '"stop"'):
        assert f"act({cmd}" in view


def test_what_a_program_said_is_shown_as_text():
    for name in ("docDebugRender", "docDebugValueRow", "docDebugLineButton", "docDebugEmpty"):
        body = _function(CODE, name)
        assert "innerHTML" not in body, name
    assert "v.textContent = value;" in _function(CODE, "docDebugValueRow")


def test_debug_says_why_in_one_line_where_it_cannot_run():
    #: The other-kind line moved to core/runtable.py (`no_debug`, L-general-4516); the window's own stays in the page.
    assert 'const DOC_DEBUG_ISOLATION = "Debug does not work in this window. Run still works.";' in CODE
    run = _function(CODE, "docRunCode")
    assert 'way.no_debug || (page === "python" && !self.crossOriginIsolated ? DOC_DEBUG_ISOLATION : "")' in run
    assert 'docRunRow("info", cannot, null);' in run
    for ext, way in runtable.TABLE.items():
        said = runtable.row(ext)["no_debug"]
        assert bool(said) != bool(way.debug) and "\n" not in said, ext
    #: A stop holds the run's ten seconds; a step starts them again.
    assert "docRunArmTimeout(docRun.id);" in _function(CODE, "docDebugAct")


def test_the_session_is_one_object_not_lets():
    assert CODE.count("\nconst DOC_DEBUG = {") == 1
    assert "\nlet docDebug" not in CODE


def test_the_debug_tabs_chord_has_a_row_so_the_sheet_lists_it():
    """OPEN row 1062: Ctrl+Shift+D was answered by the editor but had no row
    in the command table, so the keys sheet and the palette did not list it."""
    table = DOCS[DOCS.index("// DOC-COMMANDS-BEGIN") : DOCS.index("// DOC-COMMANDS-END")]
    row = table[table.index('id: "debug-panel"') :]
    row = row[: row.index("},")]
    assert 'keys: "Ctrl+Shift+D"' in row and 'docPanelToggle("debug")' in row


def test_the_lane_under_a_finger_outranks_the_theme_and_is_the_touch_floor():
    """L886: the coarse rule named the lane at two classes and the editor theme's
    0.875rem at three, so the 1.5rem never applied (14px measured at 390 under
    touch emulation, docsverify-lane.js). It names four and takes the floor."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    at = css.index("@media (pointer: coarse) {\n  .cm-editor .cm-gutters .cm-debug-gutter .cm-gutterElement")
    rule = css[at : css.index("}\n}", at)]
    assert "width: var(--target-min);" in rule


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_missing_python_ends_the_debug_session_and_says_so_where_it_shows():
    """F5 with no Python package left the Debug tab at "Running to the next breakpoint" for good, and Run the
    tests left an empty Tests tab: the reason was a line in Output, behind both."""
    script = """
    const log = [];
    const DOC_DEBUG = { on: true, said: "" };
    let docRun = { debug: true };
    const docRunRow = (_, text) => log.push("row"), docRunSetStatus = (text, on) => log.push(`status ${on}`);
    const docRunShowTab = (tab) => log.push(`tab ${tab}`), docRunOfferPython = () => {};
    const docDebugEnded = () => { DOC_DEBUG.on = docRun.debug = false; log.push("ended"); };
    %s
    docRunPythonMissing();
    log.push(DOC_DEBUG.said);
    docRunPythonMissing();
    console.log(log.join("|"));
    """ % _function(CODE, "docRunPythonMissing")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "row|status false|ended|Running Python files needs the Python runner.|row|status false|tab output"


def test_the_debug_tab_is_drawn_whenever_it_is_shown():
    """Built already on this tab (Ctrl+Shift+D, a document opened again after a session), the panel had all five
    actions lit, no hint and empty lists: only a run or a toggled breakpoint drew it."""
    show = _function(CODE, "docRunShowTab")
    assert 'if (id === "debug") docDebugRender();' in show


def test_a_document_opened_again_keeps_its_own_breakpoints():
    """The field that holds them reads `docHistoryOwner` as the state is made; it still named the document just
    left, so the breakpoints were gone from the gutter, and the next key saved the empty list."""
    reset = DOCS[DOCS.index("function docResetDocument(") :]
    reset = reset[: reset.index("function docHistoryRestore(")]
    owner = reset.index("docHistoryOwner = id;")
    assert reset.index("docHistories.set(docHistoryOwner") < owner < reset.index("EditorState.fromJSON(kept")
    assert reset.count("docHistoryOwner = id;") == 1


def test_the_run_panel_stays_under_the_apps_windows():
    """CodeMirror's own z-index for a panel is 300, over every floating window, menu and dialog here."""
    css = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".cm-panels.cm-panels-bottom {") :]
    assert "z-index: var(--layer-raised);" in rule[: rule.index("}")]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_step_pressed_on_its_button_keeps_the_focus():
    """Every step disables the step buttons until the next stop, so Step over pressed with Enter worked once
    and left the focus on the page."""
    focus = CODE[CODE.index("docDebugRender.hold = ") : CODE.index("function docDebugRender()")]
    render = _function(CODE, "docDebugRender")
    start = render.index("  const stop = DOC_DEBUG.stop;")
    body = render[start : render.index("  const line = Number(stop?.line)")]
    script = """
    const body = {}, document = { activeElement: body, body };
    const make = (cmd) => ({ dataset: { cmd }, disabled: false, setAttribute() {}, classList: { toggle() {} }, focus() { document.activeElement = this; } });
    const setLabel = () => {}, buttons = ["continue", "over", "stop"].map(make), field = make("field");
    const bar = { querySelectorAll: () => buttons, querySelector: () => buttons[0], contains: (b) => buttons.includes(b) };
    const parts = { bar }, DOC_DEBUG = { stop: { line: 1 } }, docRun = { debug: true }, seen = [];
    const paint = () => { %s; if (document.activeElement.disabled) document.activeElement = body; seen.push(document.activeElement.dataset?.cmd || "page"); };
    buttons[1].focus(); paint();
    DOC_DEBUG.stop = null; paint();
    DOC_DEBUG.stop = { line: 2 }; paint();
    DOC_DEBUG.stop = null; paint(); docRun.debug = false; paint();
    docRun.debug = true; DOC_DEBUG.stop = { line: 1 }; buttons[1].focus(); DOC_DEBUG.stop = null; paint();
    field.focus(); DOC_DEBUG.stop = { line: 3 }; paint();
    console.log(seen.join("|"));
    """ % body
    script = "const docDebugRender = {};\n" + focus + script
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "over|page|over|page|continue|page|field"


def test_stop_hands_the_focus_to_run():
    """Stop is hidden once nothing runs, so the focus goes to the dock's Run ("Run again" was the same command twice)."""
    status = _function(CODE, "docRunSetStatus")
    assert status.index("document.activeElement === docRun.stopButton") < status.index("docRunHeadSync()")
    assert '$("doc-code-run")' in status
