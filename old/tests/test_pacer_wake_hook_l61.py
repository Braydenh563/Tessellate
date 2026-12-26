"""Source text: the wake lives in two browser scripts' closures; the fake-driven checks cover the behaviour and the text checks pin the one name that joins them.

L-general-61: the companion's wake on input reaches the pacer.

`atlasRigLower.morph.run`'s waker read `nmbTempo`, a name inside avatars.js's
closure, from atlas-life.js, so `typeof nmbTempo === "object"` was never true
and the pacer's resting second-long sleep was not cut short by input. avatars.js
now hands the beat to atlas-life.js through `atlasTailCalm.rest.pacer`.
Fixed clock, fakes.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from tests._js_scope import unwrapped_whole
from tests._app_js import frontend_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
AV = frontend_text("avatars.js")
LIFE = unwrapped_whole(JS / "atlas-life.js")
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _kick() -> str:
    start = AV.index("function nameMarkBuddyKick(")
    return AV[start : AV.index("\n}\n", start) + 2]


def test_atlas_life_reads_no_name_from_avatars_closure() -> None:
    code = "\n".join(line for line in LIFE.splitlines() if not line.strip().startswith("//"))
    assert "nmbTempo" not in code
    assert "nameMarkBuddyTempo" not in code
    assert "atlasTailCalm.rest.pacer?.()" in code


def test_pacer_registers_the_hook_on_its_first_beat() -> None:
    beat = AV[AV.index("function nameMarkBuddyTempo()") :]
    assert "nameMarkBuddyParks(buddy, now)" in beat[: beat.index("\n}\n")]
    parks = AV[AV.index("function nameMarkBuddyParks(") :]
    assert "if (calm && !calm.rest.pacer) calm.rest.pacer = nameMarkBuddyKick;" in parks[: parks.index("\n}\n")]


@needs_node
@pytest.mark.parametrize(("timer", "runs"), [(7, True), (0, False)])
def test_kick_runs_the_next_beat_now_only_while_one_is_pending(timer, runs) -> None:
    script = (
        "let ran = 0, cleared = 0;\n"
        'Object.defineProperty(globalThis, "clearTimeout", { value: () => { cleared += 1; }, configurable: true });\n'
        "function nameMarkBuddyTempo() { ran += 1; }\n"
        f"const nmbTempo = {{ timer: {timer} }};\n"
        f"{_kick()}\n"
        "nameMarkBuddyKick();\n"
        "process.stdout.write(`${ran},${cleared}`);\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert out == ("1,1" if runs else "0,0")
