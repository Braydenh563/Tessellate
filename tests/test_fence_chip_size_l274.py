"""Source text: the chip sizes are theme rules in a JS object; the rendered
sizes (24 on a mouse, 44 on touch, side by side) were measured in the page."""
import pathlib

SRC = (pathlib.Path(__file__).resolve().parents[1] / "frontend/js/documents-cm-theme-rules.js").read_text()


def test_fence_chips_are_at_least_24_and_44_on_touch():
    label = SRC[SRC.index('".cm-md-fence-label": {'):SRC.index('".cm-md-fence-label:hover')]
    copy = SRC[SRC.index('".cm-md-fence-copy": {'):SRC.index('".cm-md-fence:hover .cm-md-fence-copy')]
    for block in (label, copy):
        assert 'minWidth: "24px"' in block and 'minHeight: "24px"' in block
    coarse = SRC[SRC.index('"@media (pointer: coarse)"'):]
    assert 'minWidth: "44px", minHeight: "44px"' in coarse[:400]
