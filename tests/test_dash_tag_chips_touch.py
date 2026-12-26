"""Source text: a layout rule, which only a browser can lay out (measured in the app).

L-ui-modernisation-6603: Top tags scrolled 6px inside itself on a phone.

A finger's chip reaches `--target-min` by an overhang (`.chip-interactive::after`)
past the widget body's 4px ring room, which made the body scroll. The wrapped
chips keep that reach inside the body, and rows that far apart.
"""

from __future__ import annotations

from tests._css_paths import sheets


def test_a_fingers_chip_reach_stays_inside_the_widget_body():
    css = sheets("07-whiteboard-misc.css")
    rule = css[css.index("\n  .dash-body > .entry-meta {") :]
    rule = rule[: rule.index("}")]
    assert "row-gap: calc(var(--target-min) - 1.5rem)" in rule
    assert "padding-block: calc((var(--target-min) - 1.5rem) / 2 - var(--ring-room))" in rule
