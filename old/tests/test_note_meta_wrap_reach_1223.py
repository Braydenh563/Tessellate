"""Source text: the reach is a stylesheet rule under a phone media query.

L-ui-modernisation-3257: a wrapped meta line leaves the category chip its reach on a phone."""

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend/css/01-forms-settings.css"


def test_wrapped_meta_rows_stand_a_target_apart():
    assert "row-gap: max(var(--space-2), calc(var(--target-min) - 1.5rem));" in CSS.read_text()
