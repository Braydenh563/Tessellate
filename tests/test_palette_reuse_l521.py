"""Source text: the palette's rest list kept across a close is frontend JS that pytest cannot run, so the test holds the shape of the reuse.

L-general-521: each open rebuilt the 24 rest rows (+599 nodes, 61 ms script, 270 ms task at 4x CPU); a reopen with the same rows now draws nothing.
"""

from pathlib import Path

PALETTE = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "app-palette.js").read_text(encoding="utf-8")


def test_close_keeps_the_rest_list_and_empties_a_typed_one():
    close = PALETTE[PALETTE.index("function closePalette() {") :][:900]
    assert 'if (paletteView.query !== "") {' in close
    assert 'replaceChildren()' in close[close.index('if (paletteView.query !== "")') :]


def test_open_reuses_the_kept_rows_only_when_the_same_rows_would_be_drawn():
    opened = PALETTE[PALETTE.index("async function openPalette(") :][:5200]
    assert 'paletteView.query === "" && !typed && paletteView.rows.length' in opened
    assert "row.label === paletteView.matches[i].label && row.group === paletteView.matches[i].group" in opened
    assert "paletteView.matches = kept;" in opened, "fresh actions replace the kept ones"
    assert "} else renderPalette($(\"palette-input\").value);" in opened, "any change draws afresh"
