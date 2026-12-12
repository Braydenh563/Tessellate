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
