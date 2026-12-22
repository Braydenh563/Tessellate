"""Source text: a phone's sheet, a frame out of reach and the runner's page need a browser; the rules that can run do, in node.

What a tester who had not seen the code editor being built ran into (2026-12-22), driven in Chromium before and after."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from tests.test_code_vscode import _function, _messages, _source, node, run
from tests.test_document_untitled_names import source as naming

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


@node
def test_a_function_with_no_body_is_a_problem_in_javascript_only():
    """`function f(a, {})` said "No problems" while Run said a semicolon was wrong, a line past the end."""
    body = "const fns = { check: (ext, doc) => docTreeDiagnostics(CM, stateFor(ext, doc)).map((d) => d.message) };"
    bare, method, whole, overload = run(
        ["docDiagnosticRange", "docTreeDiagnostics"],
        body,
        [
            ["check", "js", "log(1);\nfunction f(a, {})"],
            ["check", "js", "class A { go() }"],
            ["check", "js", "function f(a, {}) {}\nclass A { go() {} }"],
            ["check", "ts", "function f(a: number): void;\nfunction f(a: any) {}"],
        ],
    )
    assert bare == ["This function has no body"] and method
    assert whole == [] and overload == []


def test_a_file_with_no_name_is_named_by_its_kind():
    """New's own menu made "Untitled document" of a JavaScript file, while the templates made "untitled.js"."""
    text = _read("documents-templates.js")
    start = text.index("const docNextName =")
    rule = text[start : text.index("\n", text.index("docNextName.unnamed", start))]
    script = (
        naming()
        + "\nconst docCodeLanguages = () => [{ ext: 'js' }, { ext: 'sql' }];\nconst docs = [{ title: 'untitled.js' }, { title: 'Untitled document' }];\n"
        + rule
        + "\nprocess.stdout.write(JSON.stringify([docNextName(), docNextName('js'), docNextName('sql'), docNextName('csv'),"
        " docNextName.unnamed('untitled 2.js'), docNextName.unnamed('plan.js')]));"
    )
    out = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["Untitled document 2", "untitled 2.js", "untitled.sql", "Untitled document 2", True, False]


def test_a_runner_that_never_loaded_is_asked_for_again():
    """Source text: the app out of reach made every later run "stopped after 10 seconds" until a reload."""
    select = _function("docRunSelectFrame")
    assert "docRunSelectFrame.stale(own)" in select and "docRunSelectFrame.stale(frame)" in _function("docPyHost")
    assert "if (!docRun.frame.mmReady) return docRunSelectFrame.lost();" in _function("docRunArmTimeout")


def test_a_promise_nobody_caught_ends_a_run_as_an_error():
    """Source text: the runner says so, and both ways a run ends ask for it."""
    page = (JS.parents[1] / "src/tessellate/api/run_sandbox_assets/sandbox_page.html").read_text(encoding="utf-8")
    assert "'Uncaught (in promise) '+C.fmt([r]),line:n,rejected:true" in page
    messages = _messages(_source())
    assert messages.count("docRunSelectFrame.ended()") == 2 and "docRunSelectFrame.rejected()" in messages


def test_a_jump_lands_clear_of_the_panel_and_the_pinned_lines():
    """Source text: at 390 "Line 7" in the output went to a line behind the output sheet (661 to 685, the sheet from 405)."""
    assert "scrollMargins.of(docStickyScroll.margins)" in _function("docRunExtension")
    assert "docCmView.state.doc.lines" in _function("docRunRow")


def test_part_of_a_file_that_misses_a_name_offers_the_whole_file():
    """Source text: "total is not defined" had no word on why, after Run this statement."""
    data = _read("documents-code-data.js")
    assert "docRun.options?.range" in data and "Run the whole file" in data and "Add an example" in data


def test_rename_and_find_uses_are_reachable_without_a_key():
    """Source text: a phone's More menu has both, and Ctrl+K finds them by the words other editors use."""
    kind = _read("documents-file-kind.js")
    assert '"Find uses", () => docShowReferences()' in kind and '"Rename this name", () => docShowReferences.rename()' in kind
    assert 'words: "references usages list every use"' in _read("documents-commands.js")
