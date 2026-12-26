"""A request the server refuses that no call site catches is still said on screen.

About two dozen buttons await a save with no `try`, so a 409 or a 500 left the
press doing nothing at all, and only Settings, Logs knew.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_an_uncaught_server_refusal_is_toasted():
    source = frontend_text("status.js")
    start = source.index('window.addEventListener("unhandledrejection"')
    listener = source[start : source.index("\n});\n", start) + 5]
    script = (
        "const said = []; let on; const window = { addEventListener: (_n, fn) => (on = fn) };\n"
        "const toast = (m, bad) => said.push([m, bad]);\n"
        + listener
        + 'on({ reason: { status: 409, message: "In the bin." } }); on({ reason: new Error("a bug") });\n'
        + 'on({ reason: { status: 409, isStale: true, message: "old" } }); console.log(JSON.stringify(said));'
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [["In the bin.", True]]
