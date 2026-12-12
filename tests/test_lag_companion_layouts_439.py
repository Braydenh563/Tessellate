"""Forced layouts in the companion's timers (L-general-439, the owner's lag log of 2026-12-12).

`bundle.js setTimeout 234ms (forced layout 218)` on Notes as the wave at the pointer began: the wave's timer called
`nameMarkBuddyAct` directly, and the act's hand-over (`nameMarkBuddyBlend`) reads every part, so a timer landing
between the page's writes and its frame laid the whole page out inside the read. Every other act a timer starts goes
through `nmb.afterClean` or `nmb.afterCalm`; this one now does too. Source text: the ordering is the contract.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTICE = (ROOT / "frontend" / "js" / "avatars-notice.js").read_text(encoding="utf-8")


def test_the_wave_at_the_pointer_starts_on_a_page_a_frame_has_drawn() -> None:
    body = NOTICE[NOTICE.index("nmb.waveRest = (x, y) => {") :]
    body = body[: body.index("\n  };\n")]
    timer = body[body.index("nmb.waveRestTimer = setTimeout(") :]
    assert timer.startswith("nmb.waveRestTimer = setTimeout(() => nmb.afterCalm(() => {"), "the timer only asks for a clean frame"
    assert timer.index("nmb.afterCalm(") < timer.index('nameMarkBuddyAct("wavepointer"'), "the act starts inside that frame"
    #: A newer rest of the pointer replaces a wave already waiting for its frame, as the cleared timer would.
    assert re.search(r"if \(own !== nmb\.waveRestSerial\) return;", timer)


def test_no_companion_timer_starts_a_wave_bare() -> None:
    js = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "js").glob("avatars-*.js")))
    assert not re.search(r"setTimeout\(\(\) => \{?\s*nameMarkBuddyAct\(\"wavepointer\"", js)
