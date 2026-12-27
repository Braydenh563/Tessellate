"""Source text: the wiring runs only in a browser; measured there.

'Show all' asks for the later pages; a new Timeline search starts at the top.
"""

from pathlib import Path

from tests._app_js import app_js_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_show_all_and_timeline_search():
    js = app_js_text()
    show_all = js[js.index("async function showAll()") :][:500]
    assert "await finderSearch(true)" in show_all
    assert '$("timeline-scroll").scrollTop = 0;' in (JS / "timeline-scrubber.js").read_text(encoding="utf-8")
