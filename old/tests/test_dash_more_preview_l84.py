"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

L-general-84: the dashboard More sheet's Continue row must not overflow."""
from tests._app_js import script_file_text


def test_continue_preview_collapses_whitespace_and_clips_short():
    """Source text: the overflow is measured at 390 in a browser; this pins the preview's whitespace collapse and 30-character clip."""
    js = script_file_text("dashboard.js")
    line = next(ln for ln in js.splitlines() if "your last note" in ln and "clipText" in ln)
    assert '.replace(/\\s+/g, " ").trim()' in line
    assert ", 30)" in line
