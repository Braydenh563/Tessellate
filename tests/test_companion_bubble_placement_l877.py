"""Source text: the speech bubble tries below, left and right of the face when above would cover text (L-general-877).

Measured in the app by scratchpad/ui-sweeps/saybubble877.js (the covered samples of a 5 by 3 grid, 12 spots over the
page at 1440 and 360): the chosen place covered fewer samples than above in 10 of 12 spots at 1440, never more.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "frontend" / "js" / "avatars-lines.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")


def test_bubble_is_placed_before_it_is_clamped():
    assert "nameMarkSayPlace(bubble);" in JS
    assert JS.index("nameMarkSayPlace(bubble);") < JS.index("const shift = Math.max(0, box.right")
    for side in ("below", "left", "right"):
        assert f'["below", "left", "right"]' in JS
        assert f'.nm-say[data-side="{side}"]' in CSS


def test_a_sample_off_screen_counts_as_covered():
    body = JS[JS.index("function nameMarkSayCovered"):JS.index("function nameMarkSayPlace")]
    assert "hits += 1;\n          continue;" in body
