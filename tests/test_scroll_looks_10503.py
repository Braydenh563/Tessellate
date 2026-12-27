"""A scroll does not walk the whole page on every frame for form buttons and open menus.

A windowed list builds rows as it scrolls, which empties the live class collections both read: over 3,000 notes at 4x CPU
the two were 490 ms of the 1,710 ms of script in 80 wheel notches, 160 of 1,410 with this."""

from __future__ import annotations

import shutil

import pytest

from tests._js_run import function, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

CLOCK = "let now = 1000; Object.defineProperty(globalThis, 'performance', { value: { now: () => now } });\n"


def test_form_buttons_are_looked_for_four_times_a_second_and_once_more_after_the_scroll():
    stands = (
        CLOCK
        + """
const FORM_PRIMARY_LOOK_MS = 250, formPrimaryLook = { at: -Infinity, buttons: [], again: 0 };
let looks = 0, updates = 0, owed = [];
const formPrimaryButtons = () => [`look ${++looks}`], scrollTopUpdate = () => { updates += 1; };
globalThis.setTimeout = (fn, ms) => owed.push([now + ms, fn]);
"""
    )
    body = """
const seen = [];
for (let frame = 0; frame < 30; frame++) { seen.push(formPrimariesNow()[0]); now += 16; }
const during = looks;
now += 250;
for (const [, fn] of owed.splice(0)) fn();
return { during, last: seen.at(-1), updates, after: formPrimariesNow()[0], owed: owed.length };
"""
    out = run(function("navigation-late.js", "formPrimariesNow"), stands, body)
    assert out == {"during": 2, "last": "look 2", "updates": 1, "after": "look 3", "owed": 0}


def test_menus_are_looked_for_again_only_once_one_could_be_closed():
    stands = (
        CLOCK
        + """
let noMenuOpenAt = -Infinity, walks = 0;
const closed = [], window = {}, dragFlag = { active: () => (closed.push(now), true) };
const menu = { open: false, classList: { contains: () => !menu.open } };
const ACTION_MENUS = { *[Symbol.iterator]() { walks += 1; yield menu; } };
"""
    )
    body = """
for (let frame = 0; frame < 12; frame++) { closeActionMenusAfterScroll(null); now += 16; }
const idle = walks;
menu.open = true; window._menuOpenedAt = now;
closeActionMenusAfterScroll(null);
const fresh = closed.length;
now += 201;
closeActionMenusAfterScroll(null);
return { idle, fresh, reached: closed.length };
"""
    #: `reached`: past every early return, to the drag guard that stands before the closing itself.
    assert run(function("menus.js", "closeActionMenusAfterScroll"), stands, body) == {"idle": 1, "fresh": 0, "reached": 1}
