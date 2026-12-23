"""L-documents-106: a resize grip's setup reads no box (a forced layout of the whole page at the Documents reveal,
110 ms); the observer reports it. Where the room beside a panel decides its most, the grip says that, not a constant."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

SRC = frontend_text("sheets-selects.js")

_RUN = """
const watched = [];
globalThis.ResizeObserver = %(observer)s;
let reads = 0;
const said = {};
const handle = { setAttribute: (name, value) => { said[name] = String(value); } };
const panel = { getBoundingClientRect: () => { reads += 1; return { width: 420, height: 90 }; } };
%(track)s
trackSeparatorValue(handle, panel, 280, () => { reads += 1; return 756.4; });
const setup = { reads, said: { ...said } };
for (const done of watched) done([{ borderBoxSize: [{ inlineSize: 800, blockSize: 90 }] }]);
console.log(JSON.stringify({ setup, after: said }));
"""


def _run(observer: str) -> dict:
    if not shutil.which("node"):
        pytest.skip("needs node")
    start = SRC.index("function trackSeparatorValue(")
    track = SRC[start : SRC.index("\n}\n", start) + 2]
    out = subprocess.run(["node", "-e", _RUN % {"observer": observer, "track": track}], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def test_setup_reads_no_box_when_an_observer_exists() -> None:
    got = _run("class { constructor(done) { watched.push(done); } observe() {} }")
    assert got["setup"]["reads"] == 0
    assert got["setup"]["said"]["aria-valuenow"] == "280"


def test_the_most_a_grip_says_is_the_room_there_is() -> None:
    after = _run("class { constructor(done) { watched.push(done); } observe() {} }")["after"]
    assert (after["aria-valuemax"], after["aria-valuenow"], after["aria-valuetext"]) == ("756", "756", "800 pixels wide")


def test_without_an_observer_it_still_reads_once() -> None:
    assert _run("undefined")["setup"]["said"]["aria-valuenow"] == "420"
