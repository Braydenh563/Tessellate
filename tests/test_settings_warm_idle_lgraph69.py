"""Source text: the warm-up's scheduling needs a page and a busy main thread, so `warmLater` is lifted and run under node with stub timers.

L-graph-69: with the map open at 4x CPU, the Settings warm-up ran long tasks of up to 341 ms. Its idle callback
also fires on its 6 s timeout, when the page never went idle (the map settling), or with a sliver of a slot between
frames, and then built a surface in the middle of that work. Such a slot now waits for the next one, up to a bound, so a page that is
never idle still warms in the end.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _run(timeouts: list, left: float = 40) -> dict:
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        pytest.skip("node is not installed")
    text = (JS / "settings-body.js").read_text(encoding="utf-8")
    m = re.search(r"(?m)^  warmLater\(delay\) \{\n.*?\n  \},\n", text, re.S)
    assert m, "settings-body.js has no warmLater method"
    script = f"""
const slots = {json.dumps(timeouts)};
let warms = 0, asked = 0;
const window = {{ requestIdleCallback: (go) => {{ asked++; const t = slots.shift(); if (t !== undefined) go({{ didTimeout: t, timeRemaining: () => (t ? 0 : {left}) }}); }} }};
const setTimeout = (fn) => fn();
const SURFACES = {{ warm() {{ warms++; }},
{m.group(0)}}};
SURFACES.warmLater(3000);
console.log(JSON.stringify({{ warms, asked }}));
"""
    res = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_an_idle_slot_warms() -> None:
    assert _run([False]) == {"warms": 1, "asked": 1}


def test_a_slot_by_timeout_waits_for_idle_time() -> None:
    assert _run([True, True, False]) == {"warms": 1, "asked": 3}


def test_a_page_never_idle_still_warms_in_the_end() -> None:
    out = _run([True] * 20)
    assert out["warms"] == 1
    assert out["asked"] <= 6


def test_a_sliver_of_a_slot_is_a_busy_page() -> None:
    """Between a busy page's frames the slot can be a millisecond or two: that is no time for a 60 ms build."""
    assert _run([False, False], left=2) == {"warms": 0, "asked": 3}
