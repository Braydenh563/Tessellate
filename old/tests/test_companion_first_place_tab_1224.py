"""The companion's first place, when the tab changes while it is chosen (2026-12-24).

Seen in `test_companion_rests_3388` about one run in five: a tab pressed just after sign-in, before the companion had
settled on a perch, ended the settle with nothing said. It stayed hidden till its mind fetched it back, about three minutes."""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text

VIEWS = frontend_text("avatars-views.js")


def _fn(name: str) -> str:
    start = VIEWS.index(f"function {name}(")
    return VIEWS[start : VIEWS.index("\n}\n", start) + 3]


HARNESS = r"""
let now = 0, tab = "dashboard", frame = 0; const jobs = [], placed = [], chosen = [];
const performance = { now: () => now };
const later = (fn) => jobs.push(fn);
const requestAnimationFrame = (fn) => { const id = ++frame; jobs.push(() => id !== dead && fn(now)); return id; };
let dead = 0; const cancelAnimationFrame = (id) => (dead = id);
const requestIdleCallback = (fn) => jobs.push(fn);
const setTimeout = (fn) => jobs.push(fn);
const afterFrames = (fn) => jobs.push(fn);
const document = { hidden: false, fonts: null, getElementById: () => null };
const classes = new Set(["nmb-away"]);
const buddy = { isConnected: true, classList: { contains: (c) => classes.has(c), remove: (c) => classes.delete(c) } };
const nmb = { away: true, lonelyTouch() {} };
const nameMarkBuddyCurtained = () => false, nameMarkBuddyMenuOpen = () => false, nameMarkBuddyIndexReset = () => {};
const nameMarkBuddyTab = () => tab, nameMarkBuddyAloft = () => {}, nameMarkBuddyEnter = () => "", nameMarkBuddyWalkEnter = () => "";
const nameMarkBuddyNextSpot = (t) => (chosen.push(t), { tab: t, kind: "pinned" });
const nameMarkBuddyMoveTo = (_b, spot) => placed.push(spot.tab);
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("at", [0, 1, 2, 5, 19, 21, 22, 60])
def test_a_tab_changed_while_it_settles_starts_it_again_there(at: int) -> None:
    settle = VIEWS[VIEWS.index("const NMB_SETTLE_QUIET_MS") : VIEWS.index("function nameMarkBuddySettle(")]
    run = f"""
nameMarkBuddyAppear(buddy);
for (let i = 0; jobs.length && i < 400; i++) {{ if (i === {at}) tab = "notes"; now += 16; jobs.shift()(); }}
console.log(JSON.stringify({{ placed, away: nmb.away, hidden: classes.has("nmb-away"), left: jobs.length }}));
"""
    script = HARNESS + settle + _fn("nameMarkBuddySettle") + _fn("nameMarkBuddyAppear") + run
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-800:]
    got = json.loads(out.stdout)
    assert got["away"] is False and got["hidden"] is False and got["left"] == 0, got
    assert len(got["placed"]) == 1, "placed once, wherever the tab changed"
    if at < 19:
        assert got["placed"] == ["notes"], got
