"""Source text: the runner's JavaScript is only readable as text here; a browser run of each is in the commit notes.

L-documents-209 (JSX needs a React stand-in), L-documents-230 (a missing runner
script is a sentence, not a path).
"""

from __future__ import annotations

from pathlib import Path

CORE = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "run-core.js").read_text()


def test_jsx_gets_a_react_stand_in_on_the_first_line():
    assert "var React={createElement" in CORE
    assert "RUN_JSX_NOTICE" in CORE


def test_a_missing_runner_script_is_never_a_path():
    assert "did not load`))" not in CORE.replace("runVendorLoadLine(url)", "")
    assert "${url} did not load" not in CORE
    assert "Check the connection to the app" in CORE


def test_a_code_file_hides_the_edit_and_read_segment():
    """L-documents-210: the segment is hidden when the type has no rendered form (title 10 px to 99 px at 390 wide)."""
    kind = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "documents-file-kind.js").read_text()
    assert '$("doc-view-seg").hidden = type.ext === "mmd" || !docViewState.allows(type, "rendered")' in kind


def test_a_phone_has_rows_for_the_code_commands_that_only_had_keys():
    """L-documents-211: Go to line and Go to symbol are rows of the More menu, Debug and Run tests rows of Run's own; dead Edit as rows are not drawn.
    Find is the menu's own "Find and replace" row (L-documents-1554: a second "Find in file" row beside it was a duplicate)."""
    kind = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "documents-file-kind.js").read_text()
    for label in ("Go to line", "Go to symbol", '"Debug"', '"Run tests"'):
        assert label in kind, label
    assert "Find in file" not in kind
    assert "row.classList.toggle(\"hidden\", button.disabled)" in kind


def test_console_marks_a_cycle_instead_of_nesting_to_the_depth_limit():
    """L-documents-220: the printer lives in a JS string in the sandbox page; Chromium printed `{"n":1,"self":[Circular]}`."""
    page = (Path(__file__).resolve().parents[1] / "src/tessellate/api/run_sandbox_assets/sandbox_page.html").read_text()
    assert "return '[Circular]'" in page and "P.indexOf(v)>-1" in page


def test_a_p5_sketch_does_not_listen_for_sensors_it_may_not_have():
    """L-documents-228: Chromium logged 2 errors per run before, 0 after."""
    page = (Path(__file__).resolve().parents[1] / "src/tessellate/api/run_sandbox_assets/sandbox_page.html").read_text()
    assert "window.DeviceOrientationEvent=window.DeviceMotionEvent=undefined" in page
