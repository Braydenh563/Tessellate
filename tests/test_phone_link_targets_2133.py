"""Source text: The digest link's size is a computed style on a phone, which a unit test cannot lay out; the 390px touch run is in HISTORY."""
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "01-forms-settings.css").read_text()


def test_the_digest_line_link_takes_the_pattern_link_recipe():
    a = CSS.index(".dash-pattern-open,\n.digest-day-line > [role=\"link\"] {")
    block = CSS[a: CSS.index("}", a)]
    assert "padding-block: max(0px, calc((var(--target-min) - 1lh) / 2))" in block
    assert "margin-block: min(0px, calc((1lh - var(--target-min)) / 2))" in block
