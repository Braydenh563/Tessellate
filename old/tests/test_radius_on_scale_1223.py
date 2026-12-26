"""Source text: the rule is that stylesheets name a scale token.

L-ui-modernisation-3063: a tick box's radius is a step of the scale, not a factor of its own."""

from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend/css"


def test_no_radius_outside_the_named_steps():
    assert not [p.name for p in CSS.glob("*.css") if "calc(var(--radius) * 0.4)" in p.read_text()]
