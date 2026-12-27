"""The first-run questions never land on a surface that opened while they waited.

Found driving the tour on 2026-12-22 at 1024: the queue saw a clear screen,
waited for the notices to leave (up to 6.3 seconds), and asked "Check for
updates automatically?" on top of the tour that had opened meanwhile, so the
tour's Next took no press.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the queue")
def test_a_question_waits_for_a_tour_that_opened_during_its_wait():
    src = frontend_text("onboarding.js")
    pump = "async function firstRunPump() {" + src.split("async function firstRunPump() {", 1)[1].split("\n}\n", 1)[0] + "\n}\n"
    script = (
        "let tour = false; const shownOver = [];"
        "const firstRun = { waiting: [{ show: () => shownOver.push(tour), rank: 4, resolve() {}, slot: 'updates' }], running: false, clearSince: 0 };"
        "const firstRunSurfaceOpen = () => tour;"
        "const firstRunWelcomeDue = () => false;"
        "const whenFirstRunClear = async () => { while (tour) await new Promise((r) => setImmediate(r)); };"
        "let turns = 0;"
        #: The tour opens while the notices leave, and is closed a moment later.
        "const firstRunToastsGone = async () => { if (!turns++) { tour = true; setImmediate(() => setImmediate(() => { tour = false; })); } };"
        "globalThis.setTimeout = (fn) => setImmediate(fn);"
        + pump
        + "firstRunPump().then(() => console.log(JSON.stringify(shownOver)));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=20)
    assert json.loads(out.stdout) == [False]


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs the check")
@pytest.mark.parametrize(
    ("world", "held"),
    [
        ("{}", False),
        ("{ over: 'finder' }", True),
        ("{ over: 'finder', small: true }", False),
        ("{ focus: { value: 'boil' } }", True),
        ("{ focus: { value: ' ' } }", False),
        ("{ focus: { textContent: 'A line of a document' } }", True),
    ],
)
def test_a_question_waits_for_an_open_window_and_for_someone_typing(world, held):
    """Seen in the Windows app on 2026-12-26: the backup question opened over Find anything and took the keyboard,
    so the next Enter or Escape answered it."""
    src = frontend_text("onboarding.js")
    check = "function firstRunSurfaceOpen() {" + src.split("function firstRunSurfaceOpen() {", 1)[1].split("\n}\n", 1)[0] + "\n}\n"
    script = (
        f"const world = {world};"
        "const $ = () => null;"
        "const document = { querySelector: () => null, activeElement: world.focus || {} };"
        "const inEditable = (el) => (el === world.focus ? el : null);"
        "const activeOverlay = () => world.over && { matches: () => Boolean(world.small) };" + check + "console.log(Boolean(firstRunSurfaceOpen()));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=20)
    assert json.loads(out.stdout) is held
