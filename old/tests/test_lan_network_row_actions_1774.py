"""Source text: the row layout is CSS only; the measured numbers live in the sweep. L-general-1774 (owner): a trusted network's Stop trusting and Forget sit at the row's right edge."""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend/css/lan-lazy.css").read_text()


def test_actions_sit_right_on_the_names_line_and_forget_is_danger():
    assert "li.lan-network-row > .entry-meta > .row-actions" in CSS
    i = CSS.index("li.lan-network-row > .entry-meta > .row-actions")
    assert "margin-left: auto" in CSS[i : i + 120]
    js = (Path(__file__).resolve().parent.parent / "frontend/js/settings-controls-lan.js").read_text()
    assert "danger: true" in js[js.index("const forget = ") : js.index("const trusted = ")]
