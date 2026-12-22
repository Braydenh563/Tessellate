"""Source text: the list's first paint needs a browser, so the count function runs in node
and only its one call site is read from the source.

L-general-780: the Notes list's first draw builds one screenful of cards, not a flat
twelve, so the first style and layout of the pane pays only for what can be seen.
"""

import json
import shutil
import subprocess

import pytest

from tests._app_js import app_js_text


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_first_draw_builds_a_screenful():
    js = app_js_text()
    start = js.index("windowRows.firstScreenful = ")
    source = js[start : js.index("\n};\n", start) + 4]
    cases = [("cards", 1440, 900), ("cards", 390, 844), ("cards", 2560, 1440), ("rows", 1440, 900), ("cards", 390, 300)]
    script = f"const windowRows={{}};{source}console.log(JSON.stringify({json.dumps(cases)}.map(c=>windowRows.firstScreenful(...c, 12))))"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [8, 4, 12, 12, 2]
    assert "windowRows.firstScreenful(notesViewMode, innerWidth, innerHeight, NOTE_WINDOW.first)" in js
