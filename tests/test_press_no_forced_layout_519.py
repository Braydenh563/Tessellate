"""Source text: the timing and layout this pins are measured in a browser (the 4x CPU numbers are on the row), and pytest has none, so these pin the script that gives them.

L-general-519: a press over a control does not read the selection (a forced style and layout pass)."""
from pathlib import Path

SEL = (Path(__file__).resolve().parent.parent / "frontend/js/selection.js").read_text()


def test_mouseup_over_a_control_returns_before_the_selection_read():
    start = SEL.index('document.addEventListener("mouseup", (event) => {')
    body = SEL[start:SEL.index("});", start)]
    for need in ("button", "summary", "a[href]", "[role=tab]"):
        assert need in body
    assert body.index("[role=tab]") < body.index("syncSelectionPopup()")
    # an open popup still goes through, so a press elsewhere takes it down
    assert 'classList.contains("hidden")' in body

