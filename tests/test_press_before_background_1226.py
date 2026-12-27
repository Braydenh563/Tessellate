"""Source text: the logo's steps are read from the CSS, as node plays no animation; the rest runs the lifted script.

What stood between a press and the screen (the owner's lag log, 2026-12-26: 0 to 3 ms in the handler, 100 to 590 ms to
the screen): the window was put together again at every refresh for the logo's slow breath, and the moving background's
frames went ahead of the press's own."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend/css/03-dashboard-widgets.css").read_text(encoding="utf-8")
ART = (ROOT / "frontend/js/bg-art.js").read_text(encoding="utf-8")

#: The largest the mark is drawn (the dashboard's), in pixels, and a sharp screen's pixels to one of them.
LARGEST, SHARP = 85, 2


def _stops(name: str) -> dict[int, str]:
    body = CSS[CSS.index(f"@keyframes {name} {{") :]
    body = body[: body.index("\n}\n")]
    return {int(at): rule for ats, rule in re.findall(r"^  ([\d%, ]+) \{ (.+?) \}$", body, re.M) for at in re.findall(r"(\d+)%", ats)}


@pytest.mark.parametrize("name", ["emblem-breathe", "emblem-shadow-breathe"])
def test_the_logo_breathes_in_steps(name: str) -> None:
    """A smooth endless loop is a frame of the whole window at every refresh: 120 a second with nothing moving but this."""
    used = re.findall(rf"animation: {name} (\S+) (.+) infinite;", CSS)
    assert used == [("7s", "steps(10)")]
    #: The bottom bar's mark is on every tab at 24px: half as many steps.
    mark = re.search(r"\.emblem-mark \.emblem-art:not\(\.is-still\) :is\(([^)]+)\) \{\n  animation-timing-function: steps\((\d+)\);", CSS)
    assert mark.groups() == (".emblem-float, .emblem-shadow-breathe", "5")
    a_second = (len(_stops(name)) - 1) * 10 / 7
    assert a_second <= 15


def test_no_step_of_the_breath_can_be_seen() -> None:
    lifts = {at: float((re.search(r"translateY\(-?([\d.]+)%", rule) or [0, 0])[1]) for at, rule in _stops("emblem-breathe").items()}
    ways = [abs(lifts[at + 10] - lifts[at]) for at in range(0, 100, 10)]
    assert max(lifts.values()) == 6, "the breath is as deep as it was"
    assert max(ways) / 100 * LARGEST * SHARP / 10 <= 0.5, "at most half a pixel of the screen at a time"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_background_holds_its_picture_for_a_press() -> None:
    parts = [
        ART[ART.index("  const BG_ART_PRESS_MS") : ART.index("  // A timestamp gate")],
        ART[ART.index("  function bgArtLoop(") : ART.index("  // **Depth**")],
    ]
    script = """
let now = 0, id = 0; const due = new Map(), heard = {}, held = [];
globalThis.performance = { now: () => now };
globalThis.setTimeout = (fn, ms) => (due.set(++id, [now + ms, () => fn()]), id);
globalThis.clearTimeout = globalThis.cancelAnimationFrame = (one) => due.delete(one);
globalThis.requestAnimationFrame = (fn) => (due.set(++id, [(Math.floor(now / 16) + 1) * 16, () => fn(now)]), id);
globalThis.window = { screensaverHeld: new Set([() => held.push(now)]) };
globalThis.document = { addEventListener: (type, fn) => { heard[type] = fn; } };
const afterFrames = (fn) => requestAnimationFrame(fn);
const bgArtFrameRate = () => 30;
const next = () => [...due].sort((a, b) => a[1][0] - b[1][0])[0] || [];
const run = (to) => {
  for (let [one, at] = next(); one && at[0] <= to; [one, at] = next()) { due.delete(one); now = at[0]; at[1](); }
  now = to;
};
""" + "\n".join(parts) + """
const drawn = []; bgArtLoop({}, () => drawn.push(now)).loop();
run(1000); heard.pointerdown(); run(1090); heard.click(); run(2000);
const told = held.length, key = (one) => { const was = held.length; heard.keydown(one); return held.length - was; };
const keys = [{ key: "Enter" }, { key: "ArrowDown" }, { key: "k", ctrlKey: true }, { key: "a" }, { key: "Backspace" }, { key: "ArrowDown", repeat: true }].map(key);
process.stdout.write(JSON.stringify({ keys, before: drawn.filter((t) => t < 1000).length,
  held: drawn.filter((t) => t > 1000 && t < 1250).length,
  after: drawn.filter((t) => t > 1300).length, told }));
"""
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got["before"] >= 25 and got["after"] >= 15, got
    assert got["held"] == 0, "no frame of the background between the button going down and what it did"
    assert got["keys"] == [1, 1, 1, 0, 0, 0], "typing never stops the picture"
    assert got["told"] == 3, "a scene in a thread of its own hears the same"
