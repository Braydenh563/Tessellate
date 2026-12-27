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
        + 'on({ reason: { status: 409, write: true, message: "In the bin." } }); on({ reason: new Error("a bug") });\n'
        + 'on({ reason: { status: 404, write: false, message: "a background read" } }); on({ reason: { isStale: true, message: "old" } }); console.log(JSON.stringify(said));'
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [["In the bin.", True]]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_only_a_change_the_person_made_is_marked_a_write():
    """A background read that fails, a silent save and a read sent as a POST stay out of the way."""
    source = frontend_text("app.js")
    start = source.index("api.refuse = async")
    refuse = source[start : source.index("\n};\n", start) + 4]
    lines = source.splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("  const write = "))
    assert lines[at - 1].startswith("  const method = ")
    decide = "\n".join(lines[at - 1 : at + 1])
    assert "api.refuse(response, path, fetchOptions, silent, write && !silent);" in source
    script = (
        "const api = {}, toast = { refused: new Set() }, SPACE_ALL = 0; const setActiveSpace = () => {}, recordBrowserLog = () => {}, plainHttpError = () => 'no';\n"
        + refuse
        + "const answer = { status: 409, json: async () => ({ detail: 'no' }) }; const ask = (fetchOptions, silent, readOnly) => {\n"
        + decide
        + "\n return api.refuse(answer, '/x', fetchOptions, silent, write && !silent).catch((e) => Boolean(e.write)); };\n"
        + "Promise.all([ask({ method: 'PUT' }), ask({}), ask({ method: 'GET' }), ask({ method: 'PUT' }, true), ask({ method: 'POST' }, false, true)]).then((all) => console.log(JSON.stringify(all)));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [True, False, False, False, False]
