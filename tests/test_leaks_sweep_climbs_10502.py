"""`leaks.js` sees a leak of a few listeners a round, which its budget of 40 a round let by (reported 2026-12-26)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from tests._js_run import function, run

SWEEPS = Path(__file__).resolve().parents[1] / "scratchpad" / "ui-sweeps"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_few_listeners_lost_each_round_are_a_finding_and_a_step_is_not():
    rounds = {
        "five a round": [3332, 3337, 3342, 3347, 3352],
        "five a round, a tab warmed and let go": [3323, 3356, 3333, 3338, 3343],
        "a tab drawn late": [3332, 3360, 3332, 3332, 3332],
        "one step": [3300, 3310, 3310, 3338, 3338],
        "two rounds": [3300, 3310, 3320],
    }
    body = "const out = {}; for (const [name, n] of Object.entries(R)) out[name] = usualStep(n.map((listeners) => ({ listeners })), 'listeners'); return out;"
    out = run(function("leaks.js", "usualStep", SWEEPS), f"const R = {json.dumps(rounds)};", body)
    assert out == {"five a round": 5, "five a round, a tab warmed and let go": 5, "a tab drawn late": 0, "one step": 0, "two rounds": 0}
    assert "if (lost > 1) findings.push(" in (SWEEPS / "leaks.js").read_text(encoding="utf-8")
