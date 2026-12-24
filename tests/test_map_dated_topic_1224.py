"""A mind map topic with a date keeps its name whole (2026-12-24: the date took the row, the name broke at every letter)."""

from tests._css_paths import CSS_DIR


def test_a_dated_topics_name_goes_under_its_date():
    """Source text: the row is CSS alone, and both halves are needed (wrapping, and a name that asks for room)."""
    css = (CSS_DIR / "library-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(".wb-map-node-body:has(.wb-map-mark-due) {") :][:400]
    assert "flex-wrap: wrap;" in rule
    assert "flex-basis: 7em;" in rule[rule.index(".wb-map-text {") :]
