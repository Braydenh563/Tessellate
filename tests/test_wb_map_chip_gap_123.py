"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-123: the Map chip holds its icon and the picker a token apart (measured 6.4px icon to word, 10.4px from the picker at 1440)."""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "07-whiteboard-misc.css").read_text()


def test_map_chip_gap_is_a_token():
    block = CSS.split(".wb-topbar #wb-map-chip:not([hidden]) {")[1].split("}")[0]
    assert "gap: var(--space-2)" in block and "margin-inline-start: var(--space-2)" in block
    assert "margin: 0" in CSS.split(".wb-topbar #wb-map-chip .ph-lead {")[1].split("}")[0]
