"""Source text: the committed fit sweep (L-graph-95) covers each layout at both sizes with its thresholds.

`scratchpad/ui-sweeps/graphfitlayouts.js` replaced `graphfitmargins.js`: it must keep naming every
layout, both viewports and the two numbers it asserts (2% centring, 90% fill), or a drift in the fit
would stop being measured.
"""

from __future__ import annotations

from pathlib import Path

SWEEP = Path(__file__).resolve().parent.parent / "scratchpad" / "ui-sweeps" / "graphfitlayouts.js"


def test_the_fit_sweep_names_every_layout_size_and_threshold():
    text = SWEEP.read_text(encoding="utf-8")
    for name in ("force", "arc", "arc-nomap", "radial", "tessellation", "1280x800", "2560x1440"):
        assert name in text
    assert "> 0.02" in text and "< 0.9" in text
    assert "#graph-zoom" in text and "#graph-minimap" in text
    assert not (SWEEP.parent / "graphfitmargins.js").exists()
