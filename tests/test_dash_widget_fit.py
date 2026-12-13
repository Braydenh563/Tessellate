"""Source text: a layout is a browser measurement, so these read the rules (the count is `dashfit.js`).

Dashboard tool widgets fit their cards (the owner, 2026-12-13: a Scientific Calculator's pad ran 165px past its card
and the Stopwatch's icons ran over its text).

The browser count is `scratchpad/ui-sweeps/dashfit.js` (descendants past their card, every widget, 1280/1536/1920/700/390
at scale 1 and 1.25: Calculator 24 to 30 before at four of five widths, Stopwatch 1 at 700, 0 after); these hold the rules
a file can say, so a layout answering to the window again fails here before a sweep runs.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT_CSS = (ROOT / "frontend" / "css" / "reply-kit-lazy.css").read_text(encoding="utf-8")
CLOCK_CSS = (ROOT / "frontend" / "css" / "utilities-lazy.css").read_text(encoding="utf-8")
SWEEP = (ROOT / "scratchpad" / "ui-sweeps" / "dashfit.js").read_text(encoding="utf-8")
GATE = (ROOT / "scripts" / "gate.sh").read_text(encoding="utf-8")


def test_scientific_sits_beside_the_digits_only_when_the_panes_are_wide() -> None:
    """A widget card is 320 to 440px; the two grids need 600px of panes. The window's width says nothing about the card's."""
    assert re.search(r"\.calc-panes \{[^}]*container: calc-panes / inline-size;", KIT_CSS)
    side = KIT_CSS.split("@container calc-panes (min-width: 600px) {", 1)[1].split("\n}\n\n", 1)[0]
    assert ".calc-pane.is-sci" in side
    # No bare window rule lays the grids out in two columns.
    outside = KIT_CSS.replace(side, "")
    assert "grid-template-columns: minmax(0, 1fr) minmax(0, 1fr)" not in outside


def test_the_entry_and_the_keys_stay_inside_the_card() -> None:
    assert re.search(r"\.calc-input \{[^}]*width: 100%;[^}]*min-width: 0;", KIT_CSS)
    assert re.search(r"\.calc-keys > button \{[^}]*min-width: 0;[^}]*white-space: nowrap;", KIT_CSS)
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in KIT_CSS.split(".calc-keys {", 1)[1][:120]
    assert "!important" not in KIT_CSS.split("**Side by side only where there is room**", 1)[1][:900]


def test_a_running_clock_row_takes_two_lines_in_a_narrow_widget() -> None:
    assert re.search(r"\.clock-inline \{\s*container: clock-inline / inline-size;", CLOCK_CSS)
    narrow = CLOCK_CSS.split("@container clock-inline (max-width: 599.98px) {", 1)[1].split("\n}\n", 1)[0]
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in narrow
    assert ".clock-name" in narrow and ".clock-time" in narrow


def test_the_overflow_sweep_fails_on_a_spill_and_runs_in_the_gate() -> None:
    assert "process.exit(bad ? 1 : 0)" in SWEEP and "!r.spill && !r.overlap" in SWEEP
    assert re.search(r"for s in [a-z0-9 ]*\bdashfit\b", GATE)
