"""Source text: the drag itself is measured in the running app (320 to 420px on a 100px drag), not in a unit.

L-documents-1343: the code panel (snippets, Sections) has the sidebars' drag handle, measured 320 to 420px on a 100px drag."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def test_the_code_panel_has_a_grip_with_keys_and_a_remembered_width():
    js = (ROOT / "js" / "documents-findings.js").read_text(encoding="utf-8")
    # one `docSideGrip` builds both right-hand panels' grips (merge 187c1545), so the class call also carries `cls`
    assert 'handle.classList.add("sidebar-resize", ...cls)' in js
    assert "trackSeparatorValue(handle, panel()" in js and "trackSeparatorValue.drag(" in js
    for key in ("ArrowLeft", "ArrowRight", "Home", "dblclick"):
        assert key in js
    assert "const side = trackSeparatorValue.codeSide();" in (ROOT / "js" / "documents-codekit.js").read_text(encoding="utf-8")


def test_the_panel_width_is_a_property_and_the_grip_goes_with_the_panel():
    css = (ROOT / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "flex: 0 0 20rem" in css
    assert ".doc-code-side-resize:has(+ .doc-code-side.hidden)" in css
    # relative, not static: the grip's ::after hit area anchors to it, and a static one covered the panel's close button.
    assert ".doc-code-side-resize.sidebar-resize {\n  position: relative;" in css
