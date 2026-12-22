"""Source text: one test reads the stylesheet, which node cannot draw; the rest run the guard itself.

A boot that fails says what failed, once, with a way out beside it.

Measured on 2026-12-22 with app.js blocked: the guard rewrote its line for
every error, status-bar.js's observer threw on each rewrite, and the page
looped until it was closed. "Try again" came at 8 seconds and could not be
pressed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[1] / "frontend" / "js" / "boot-guard.js"

STUB = """
const heard = [], timers = [], writes = [];
const made = {};
const el = (tag) => ({ tag, set id(v) { made[v] = this; }, setAttribute() {}, addEventListener() {},
  set textContent(v) { this.text = v; writes.push(v); react(); } });
const removed = [];
const splash = { dataset: {}, removeAttribute: (name) => removed.push(name), classList: { contains: () => false }, appendChild() {} };
globalThis.window = { addEventListener: (kind, fn, capture) => heard.push([kind, fn, Boolean(capture)]) };
globalThis.document = { documentElement: { dataset: {} }, addEventListener() {}, createElement: el,
  getElementById: (id) => (id === "boot-splash" ? splash : made[id] || null) };
globalThis.fetch = () => Promise.resolve();
globalThis.setTimeout = (fn) => timers.push(fn);
//: A tag's own error does not bubble: only the capturing listener hears it.
const fire = (event) => heard.filter(([k, , capture]) => k === "error" && (capture || !event.target)).forEach(([, fn]) => fn(event));
let depth = 0, react = () => {};
"""


def drive(script: str) -> list[str]:
    out = subprocess.run(
        ["node", "-e", STUB + GUARD.read_text(encoding="utf-8") + script + ";console.log(JSON.stringify(writes));"],
        capture_output=True, text=True, check=True, timeout=20,
    )
    return json.loads(out.stdout)


pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node runs the guard")


def test_an_observer_that_throws_on_the_message_does_not_loop():
    """The observer is the reaction: writing the line makes a new, different error."""
    writes = drive(
        "react = () => { if (depth++ < 50) fire({ message: 'broken ' + depth, filename: '/js/status-bar.js' }); };"
        "fire({ message: 'LAZY_MODULES is not defined', filename: '/js/lazy-entries.js' })"
    )
    assert len([w for w in writes if w != "Try again"]) == 1


def test_the_first_failure_stays_and_brings_its_button():
    writes = drive(
        "fire({ message: 'first', filename: '/js/a.js' }); fire({ message: 'second', filename: '/js/b.js' });"
        "timers.forEach((fn) => fn())"
    )
    assert "first" in writes[0]
    assert writes[1:] == ["Try again"]


def test_a_script_that_did_not_load_is_named():
    writes = drive("fire({ target: { tagName: 'SCRIPT', src: 'http://127.0.0.1/js/app.js?v=1' } })")
    assert "did not load (app.js)" in writes[0]


def test_a_slow_boot_still_says_so_twice():
    writes = drive("timers.forEach((fn) => fn())")
    assert writes[0].startswith("Still loading") and writes[-1].startswith("This is taking longer")


def test_a_failed_start_shows_no_progress():
    css = (GUARD.parents[1] / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    assert ".boot-splash[data-failed] .boot-splash-progress,\n.boot-splash[data-failed] .boot-splash-tip {\n  display: none;" in css
    assert drive("fire({ message: 'x', filename: '/js/a.js' }); writes.push('failed' in splash.dataset)")[-1] is True


def test_a_screen_reader_can_reach_the_message_and_the_button():
    """The splash is `aria-hidden` while it is a picture; the alert inside it was never read out."""
    assert drive("timers[0](); writes.push(removed)")[-1] == ["aria-hidden"]
