"""L-general-78: what a toggle reveals fades in over --ui-fast (opacity only), as the motion sweep found it."""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "10-responsive.css").read_text(encoding="utf-8")
FADED = [".dock-arrange", "#notes-rail", "#category-list", ".legend-toggle.legend-off", ".graph-pane", ".doc-back-label", ".doc-ai-label"]


def test_revealed_elements_fade_in_by_opacity_alone() -> None:
    tail = CSS[CSS.index("L-general-78") :]
    block = tail[tail.index("*/") + 2 : tail.index("{")]
    assert "animation: ui-fade var(--ui-fast) var(--ease-out);" in tail[tail.index("{") :], "opacity-only fade"
    sels = [x.strip() for x in block.split(",")]
    for want in FADED:
        assert want in sels, f"{want} should fade in"
