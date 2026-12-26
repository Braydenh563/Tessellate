"""Source text: the pop-out panel brings the theme in use into view when it opens (27 cards, so it is often below the fold)."""

from pathlib import Path

PANEL = Path(__file__).resolve().parents[1] / "frontend" / "js" / "appearance-panel.js"


def test_the_appearance_panel_scrolls_to_the_theme_in_use():
    js = PANEL.read_text(encoding="utf-8")
    opened = js[js.index("async function openAppearancePanel(") : js.index("function closeAppearancePanel(")]
    assert '#theme-presets [aria-pressed="true"]' in opened
    assert 'scrollIntoView({ block: "nearest" })' in opened
