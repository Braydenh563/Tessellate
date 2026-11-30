"""SH12 (audit 1031, L-world-class-844): the Personas pane's press drew the greeting face in the press.

Opening Settings, Personas was the one pane over 200 ms from click to paint at 4x
CPU (168 to 216 ms over three visits; every other pane 72 to 184). The press drew
the dashboard greeting's face (`paintDashboardPersonaMark`, an Atlas face, 20 to
58 ms at 4x) inside the click, again on every visit, though the face had not
changed. The rows' faces were already drawn a frame on (INBOX 1696 f); the greeting
face now is too, and a face already showing that persona is not drawn again.

Reads source text because the saving is a frame's timing in a real browser at 4x
CPU (measured with Event Timing, numbers on the ledger row); the call shape that
gives it, the later draw and the unchanged-face skip, is what a unit can hold.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"


def _fn(path: Path, name: str) -> str:
    text = path.read_text(encoding="utf-8")
    found = re.search(rf"^([ ]*)function {name}\(.*?^\1\}}\n", text, re.S | re.M)
    assert found, name
    return found.group(0)


def test_the_pane_asks_for_the_greeting_face_a_frame_on():
    body = _fn(JS / "personas-pane.js", "renderDashboardPersonaSelect")
    assert "paintDashboardPersonaMark({ later: true })" in body


def test_a_face_already_showing_that_persona_is_not_drawn_again():
    body = _fn(JS / "wiring.js", "paintDashboardPersonaMark")
    assert "markFor" in body and "return" in body
    #: The later draw reads the persona when it runs: a pick made inside the frame wins.
    assert re.search(r"later\s*\?\s*afterFrames\(", body)
    assert body.count("dashboardGreetingPersona()") >= 2
