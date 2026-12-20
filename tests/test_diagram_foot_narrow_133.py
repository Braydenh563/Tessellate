"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-133: the builder's foot holds one line per control at 720, 1024 and 1440.

Measured 2026-12-20 (the dialog opened on an ER source, text-node line tops per footer control): no control wraps at the
three widths, the three view buttons share one top, and under 720px the views are icons with their names as labels.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EMBED = (ROOT / "frontend" / "js" / "diagram-embed.js").read_text()
CSS = (ROOT / "frontend" / "css" / "diagram-lazy.css").read_text()


def test_views_are_icons_with_a_name_and_the_open_button_is_short():
    assert '["canvas", "Picture", "image"]' in EMBED and 'b.setAttribute("aria-label", label)' in EMBED
    assert 'smallButton("ph:folder-open Open...", "Open an existing diagram:' in EMBED


def test_foot_never_wraps_inside_a_control():
    assert ".dgm-dialog .space-dialog-actions button {\n  white-space: nowrap;" in CSS
    assert "@media (max-width: 599.98px) {\n  .dgm-views .ph-text {\n    display: none;" in CSS
    assert "@media (max-width: 819.98px) {\n  .dgm-viewnote {\n    display: none;" in CSS
