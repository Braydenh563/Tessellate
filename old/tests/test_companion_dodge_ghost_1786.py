"""Source text: the restyle count is a tracing measurement no unit test can take, so the dodge body is read for `inert`;
the node harness below asserts the behaviour. L-general-1786: a dodge (a popup over the companion) faded it with `inert` on `#nm-buddy`. `inert` is inherited, so
each toggle restyled all 930 parts drawn inside the face (tracing at 1x: 930 elements, 12 to 18 ms; 6 for the writes
below), and a tab switch that opened a popup over it paid it twice in frames of 92 ms at 4x. The faded companion still
leaves the tab order and the accessibility tree, through its controls, and gives them back as they were."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORLD = (ROOT / "frontend/js/avatars-world.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend/css/characters-lazy.css").read_text(encoding="utf-8")


def _dodge_body() -> str:
    return WORLD[WORLD.index("  function nameMarkBuddyDodge() {") : WORLD.index("  nameMarkBuddyDodge.box = ")]


def test_a_dodge_never_sets_inert_on_the_companion() -> None:
    body = _dodge_body()
    assert "inert" not in re.sub(r"//:.*", "", body)
    assert "nameMarkBuddyDodge.ghost(buddy, over)" in body


def test_the_faded_companion_takes_no_pointer() -> None:
    for part in (".nm-buddy-face", ".nmb-size-grip", ".nm-say"):
        assert f"#nm-buddy.nmb-dodge {part}" in CSS


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_ghost_takes_controls_out_and_gives_them_back() -> None:
    body = _dodge_body()
    ghost = body[body.index("  nameMarkBuddyDodge.ghost = ") :]
    harness = """
const document = { activeElement: null };
const el = (tabindex) => { const a = new Map(tabindex === null ? [] : [["tabindex", tabindex]]); const e = {
  getAttribute: (k) => (a.has(k) ? a.get(k) : null), hasAttribute: (k) => a.has(k), setAttribute: (k, v) => a.set(k, String(v)),
  removeAttribute: (k) => a.delete(k), blur() { document.activeElement = null; }, attrs: a };
  Object.defineProperty(e, "tabIndex", { set: (v) => a.set("tabindex", String(v)) }); return e; };
const face = el(null), say = el("0");
document.activeElement = face;
const buddy = { querySelectorAll: () => [face, say] };
function nameMarkBuddyDodge() {}
""" + ghost + """
const snap = () => ({ face: Object.fromEntries(face.attrs), say: Object.fromEntries(say.attrs) });
nameMarkBuddyDodge.ghost(buddy, true);
const on = snap(); const focus = document.activeElement;
nameMarkBuddyDodge.ghost(buddy, false);
process.stdout.write(JSON.stringify({ on, focus, off: snap() }));
"""
    run = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-1500:]
    got = json.loads(run.stdout)
    assert got["on"]["face"]["tabindex"] == "-1" and got["on"]["face"]["aria-hidden"] == "true"
    assert got["on"]["say"]["tabindex"] == "-1" and got["focus"] is None
    assert got["off"] == {"face": {}, "say": {"tabindex": "0"}}
