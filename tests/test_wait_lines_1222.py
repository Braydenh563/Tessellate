"""The lines shown while you wait are true (audit 2026-12-22 b1 harness): notes are rows in a database, not
"plain markdown on disk", and "nothing is sent anywhere" stood with web search on or a hosted model set."""

import json
import subprocess

from tests._app_js import with_pieces


def _lines(is_local, web) -> list[str]:
    src = with_pieces("chat-progress.js")
    start = src.index("  const PROGRESS_MUSINGS = [")
    block = src[start : src.index("  //: How long to wait before showing one.", start)]
    pre = f"const modelStatus = {json.dumps(is_local)} === null ? null : {{ is_local: {json.dumps(is_local)} }}; const prefsCache = {{ web_search_enabled: {json.dumps(web)} }};"
    out = subprocess.run(["node", "-e", f"{pre}\n{block}\nconsole.log(JSON.stringify(progressMusings()))"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_nothing_is_sent_anywhere_only_when_nothing_is():
    line = "Everything here runs on your machine, nothing is sent anywhere."
    assert line in _lines(True, False)
    assert not any("nothing is sent" in said for case in ((True, True), (False, False), (None, False)) for said in _lines(*case))


def test_no_line_says_notes_are_files():
    assert not any("on disk" in said for said in _lines(True, False))
