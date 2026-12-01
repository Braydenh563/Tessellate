"""L-general-84: the dashboard More sheet's Continue row must not overflow."""
from tests._app_js import script_file_text


def test_continue_preview_collapses_whitespace_and_clips_short():
    js = script_file_text("dashboard.js")
    line = next(ln for ln in js.splitlines() if "your last note" in ln and "clipText" in ln)
    assert '.replace(/\\s+/g, " ").trim()' in line
    assert ", 30)" in line
