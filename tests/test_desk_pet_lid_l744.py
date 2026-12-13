"""Source text: pointer hit-testing on the desk companion's SVG needs a browser (measured by deskcpu.js); the lid rule is read here.

L744: the desk companion's figure sits under one flat box, so a moving pointer meets the box, not
the figure's SVG parts (deskcpu moving 3.2 and 3.76% of a core before, 1.63 to 2.13% after)."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "desk-companion-lazy.css").read_text(encoding="utf-8")
SWEEP = (Path(__file__).resolve().parents[1] / "scratchpad" / "ui-sweeps" / "deskcpu.js").read_text(encoding="utf-8")


def test_the_figure_is_under_a_lid():
    assert re.search(r"\.desk-pet \{\s*position: relative;\s*\}", CSS)
    lid = re.search(r"\.desk-pet::after \{([^}]*)\}", CSS)
    assert lid and 'content: ""' in lid.group(1) and "inset: 0" in lid.group(1)
    assert "pointer-events: none" not in lid.group(1)


def test_the_moving_budget_is_no_longer_an_expected_failure():
    assert "const XFAIL = {};" in SWEEP
